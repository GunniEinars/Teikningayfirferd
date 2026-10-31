//! Windows Job Object lifecycle management for bridge (analysis engine) children.
//!
//! ## Why this module exists
//!
//! The desktop shell runs every analysis step as a child process: the bundled,
//! self-contained `bim_bridge.exe` (or, in development, a Python interpreter
//! running `bim_bridge.py`). That child performs the engine work, including the
//! *billable* visual-analysis pass that issues DeepSeek requests.
//!
//! If the desktop process terminates unexpectedly — a crash, a Task Manager
//! "End task", a power loss — the child is not killed by the operating system:
//! it keeps running as an orphan, continues issuing billable provider requests,
//! holds the project SQLite database open and cannot be stopped from the UI
//! (the UI no longer exists). Ordinary graceful shutdown was equally unsafe: the
//! shell never killed in-flight children on exit.
//!
//! ## The mechanism
//!
//! Windows provides exactly this primitive: a *job object*. We create one job,
//! configure it with `JOB_OBJECT_LIMIT_KILL_ON_JOB_CLOSE`, and assign every
//! bridge child to it. The job handle is held for the entire lifetime of the
//! desktop process. When the process terminates for **any** reason, the kernel
//! closes that handle, and because `KILL_ON_JOB_CLOSE` is set, it terminates
//! every process still in the job. Job membership is inherited, so any
//! grandchild the engine might ever spawn is covered as well.
//!
//! ## What this deliberately does not change
//!
//! * **Stop** still kills the one in-flight child directly (`JobManager::stop`);
//!   the job only acts when the job handle itself closes.
//! * **Pause/Resume** still use the engine's durable, per-run control file.
//! * Completed tasks, observations, findings and audit history are untouched:
//!   the engine commits each task to SQLite independently, and an interrupted
//!   in-flight task is reverted to a recoverable `pending` state by the engine's
//!   normal recovery path on the next run.
//!
//! Assignment is best-effort and never fails an analysis: if the job cannot be
//! created or a child cannot be assigned (for example a restricted parent job on
//! an old Windows version), the child still runs normally and the reason is
//! written to stderr for diagnostics.

use std::io;
use std::process::Child;

#[cfg(windows)]
mod platform {
    use super::*;
    use std::ffi::c_void;
    use std::os::windows::io::AsRawHandle;
    use std::sync::OnceLock;

    /// `JOB_OBJECT_LIMIT_KILL_ON_JOB_CLOSE`: terminate every process in the job
    /// when the last handle to the job is closed (which the kernel does when the
    /// owning process terminates).
    const JOB_OBJECT_LIMIT_KILL_ON_JOB_CLOSE: u32 = 0x0000_2000;

    /// `JOBOBJECTINFOCLASS::JobObjectExtendedLimitInformation`.
    const JOB_OBJECT_EXTENDED_LIMIT_INFORMATION: u32 = 9;

    #[repr(C)]
    struct JobObjectBasicLimitInformation {
        per_process_user_time_limit: i64,
        per_job_user_time_limit: i64,
        limit_flags: u32,
        minimum_working_set_size: usize,
        maximum_working_set_size: usize,
        active_process_limit: u32,
        affinity: usize,
        priority_class: u32,
        scheduling_class: u32,
    }

    #[repr(C)]
    struct IoCounters {
        read_operation_count: u64,
        write_operation_count: u64,
        other_operation_count: u64,
        read_transfer_count: u64,
        write_transfer_count: u64,
        other_transfer_count: u64,
    }

    #[repr(C)]
    pub(super) struct JobObjectExtendedLimitInformation {
        basic_limit_information: JobObjectBasicLimitInformation,
        io_info: IoCounters,
        process_memory_limit: usize,
        job_memory_limit: usize,
        peak_process_memory_used: usize,
        peak_job_memory_used: usize,
    }

    #[link(name = "kernel32")]
    extern "system" {
        fn CreateJobObjectW(
            lp_job_attributes: *mut c_void,
            lp_name: *const u16,
        ) -> *mut c_void;
        fn SetInformationJobObject(
            h_job: *mut c_void,
            job_object_information_class: u32,
            lp_job_object_information: *const c_void,
            cb_job_object_information_length: u32,
        ) -> i32;
        fn AssignProcessToJobObject(h_job: *mut c_void, h_process: *mut c_void) -> i32;
        #[cfg(test)]
        fn IsProcessInJob(
            process_handle: *mut c_void,
            job_handle: *mut c_void,
            result: *mut i32,
        ) -> i32;
        fn CloseHandle(h_object: *mut c_void) -> i32;
    }

    /// An owned Windows job object configured to kill its members when the job
    /// handle closes.
    ///
    /// The kernel handle is stored as `isize` so the type is trivially
    /// `Send + Sync` (kernel object handles are thread-safe by design) without
    /// any `unsafe impl`.
    pub struct JobObject {
        handle: isize,
    }

    impl JobObject {
        /// Create a job object with `KILL_ON_JOB_CLOSE` set.
        pub fn create() -> io::Result<Self> {
            unsafe {
                let handle = CreateJobObjectW(std::ptr::null_mut(), std::ptr::null());
                if handle.is_null() {
                    return Err(io::Error::last_os_error());
                }
                let mut info: JobObjectExtendedLimitInformation = std::mem::zeroed();
                info.basic_limit_information.limit_flags = JOB_OBJECT_LIMIT_KILL_ON_JOB_CLOSE;
                let ok = SetInformationJobObject(
                    handle,
                    JOB_OBJECT_EXTENDED_LIMIT_INFORMATION,
                    &info as *const _ as *const c_void,
                    std::mem::size_of::<JobObjectExtendedLimitInformation>() as u32,
                );
                if ok == 0 {
                    let err = io::Error::last_os_error();
                    let _ = CloseHandle(handle);
                    return Err(err);
                }
                Ok(Self {
                    handle: handle as isize,
                })
            }
        }

        /// Assign a spawned child process to this job.
        ///
        /// Must be called promptly after `spawn` so that any process the child
        /// subsequently starts inherits job membership.
        pub fn assign(&self, child: &Child) -> io::Result<()> {
            unsafe {
                let ok = AssignProcessToJobObject(
                    self.handle as *mut c_void,
                    child.as_raw_handle() as *mut c_void,
                );
                if ok == 0 {
                    return Err(io::Error::last_os_error());
                }
            }
            Ok(())
        }

        /// True when `child` is a member of this job (test/diagnostic helper).
        #[cfg(test)]
        pub fn contains(&self, child: &Child) -> io::Result<bool> {
            let mut result: i32 = 0;
            unsafe {
                let ok = IsProcessInJob(
                    child.as_raw_handle() as *mut c_void,
                    self.handle as *mut c_void,
                    &mut result,
                );
                if ok == 0 {
                    return Err(io::Error::last_os_error());
                }
            }
            Ok(result != 0)
        }
    }

    impl Drop for JobObject {
        fn drop(&mut self) {
            unsafe {
                let _ = CloseHandle(self.handle as *mut c_void);
            }
        }
    }

    /// The process-wide crash-cleanup job, created once on first use.
    ///
    /// The returned reference lives for the process lifetime; its `Drop` never
    /// runs for a `static`/`OnceLock`, so the handle stays open until the process
    /// terminates — which is precisely the trigger we rely on.
    pub fn global() -> Option<&'static JobObject> {
        static JOB: OnceLock<Option<JobObject>> = OnceLock::new();
        JOB.get_or_init(|| match JobObject::create() {
            Ok(job) => Some(job),
            Err(err) => {
                eprintln!(
                    "[bim] could not create the crash-cleanup job object ({err}); \
                     bridge children will not be tracked and may survive an \
                     unexpected shutdown"
                );
                None
            }
        })
        .as_ref()
    }
}

#[cfg(not(windows))]
mod platform {
    use super::*;

    /// Non-Windows stub: there is no job-object concept to apply. The desktop
    /// shell is Windows-only, so this exists only to keep the crate buildable
    /// elsewhere.
    pub struct JobObject;

    impl JobObject {
        pub fn create() -> io::Result<Self> {
            Err(io::Error::new(
                io::ErrorKind::Unsupported,
                "Windows job objects are unavailable on this platform",
            ))
        }

        pub fn assign(&self, _child: &Child) -> io::Result<()> {
            Err(io::Error::new(
                io::ErrorKind::Unsupported,
                "Windows job objects are unavailable on this platform",
            ))
        }

        #[cfg(test)]
        pub fn contains(&self, _child: &Child) -> io::Result<bool> {
            Ok(false)
        }
    }

    pub fn global() -> Option<&'static JobObject> {
        None
    }
}

#[cfg(test)]
pub use platform::JobObject;

/// Assign a freshly spawned bridge child to the process-wide crash-cleanup job.
///
/// Best-effort: a failure is reported to stderr but never aborts the analysis,
/// because the child is already running and a functioning analysis is preferable
/// to a hard failure on an environment where job assignment is restricted.
pub fn assign_child(child: &Child) {
    let Some(job) = platform::global() else {
        return;
    };
    if let Err(err) = job.assign(child) {
        eprintln!(
            "[bim] could not assign bridge child {} to the crash-cleanup job \
             object: {err}",
            child.id()
        );
    }
}

/// True when `child` is a member of the process-wide crash-cleanup job.
///
/// `None` when the job was never created or membership cannot be queried. Used
/// by the test suite to prove that `Bridge` children are actually tracked.
#[cfg(test)]
pub fn is_in_global_job(child: &Child) -> Option<bool> {
    let job = platform::global()?;
    job.contains(child).ok()
}

#[cfg(all(test, windows))]
mod tests {
    use super::*;
    use std::process::{Command, Stdio};
    use std::time::{Duration, Instant};

    const CREATE_NO_WINDOW: u32 = 0x0800_0000;

    #[cfg(windows)]
    use std::os::windows::process::CommandExt;

    // `kernel32` calls used only to observe an arbitrary (grand)child process.
    #[link(name = "kernel32")]
    extern "system" {
        fn OpenProcess(
            dw_desired_access: u32,
            b_inherit_handle: i32,
            dw_process_id: u32,
        ) -> *mut std::ffi::c_void;
        fn WaitForSingleObject(h_handle: *mut std::ffi::c_void, dw_milliseconds: u32) -> u32;
        fn CloseHandle(h_object: *mut std::ffi::c_void) -> i32;
    }

    const SYNCHRONIZE: u32 = 0x0010_0000;
    const WAIT_TIMEOUT: u32 = 0x0000_0102;

    /// True while `pid` names a live (non-terminated) process.
    fn process_alive(pid: u32) -> bool {
        unsafe {
            let handle = OpenProcess(SYNCHRONIZE, 0, pid);
            if handle.is_null() {
                return false;
            }
            let result = WaitForSingleObject(handle, 0);
            let _ = CloseHandle(handle);
            result == WAIT_TIMEOUT
        }
    }

    fn sleeper_command() -> Command {
        // `ping` loops on the loopback interface for ~119 s, needs no network and
        // no extra binaries beyond the OS. Redirect pipes so a full stdout buffer
        // can never interfere.
        let mut cmd = Command::new("cmd");
        cmd.args(["/C", "ping", "-n", "120", "127.0.0.1"])
            .stdin(Stdio::null())
            .stdout(Stdio::null())
            .stderr(Stdio::null());
        cmd.creation_flags(CREATE_NO_WINDOW);
        cmd
    }

    fn wait_until_dead(pid: u32, timeout: Duration) -> bool {
        let deadline = Instant::now() + timeout;
        while Instant::now() < deadline {
            if !process_alive(pid) {
                return true;
            }
            std::thread::sleep(Duration::from_millis(100));
        }
        !process_alive(pid)
    }

    #[test]
    fn extended_limit_information_layout_matches_windows() {
        // The FFI struct must exactly match the Win32 layout, or
        // SetInformationJobObject would read past the supplied buffer.
        assert_eq!(
            std::mem::size_of::<super::platform::JobObjectExtendedLimitInformation>(),
            144,
            "JOBOBJECT_EXTENDED_LIMIT_INFORMATION must be 144 bytes on 64-bit Windows"
        );
    }

    #[test]
    fn bridge_spawned_child_is_assigned_to_the_crash_cleanup_job() {
        // The wiring under test is `Bridge::spawn` -> job assignment; `cmd.exe`
        // is used only as a stand-in launcher for the real engine executable.
        let bridge = crate::bridge::Bridge {
            python: std::path::PathBuf::from("cmd.exe"),
            script: None,
            engine_dir: None,
            api_key: crate::credentials::SecretString::default(),
            v2_live_consent: None,
            v2_qualification_root: None,
        };
        let mut child = bridge
            .spawn(&["/C", "ping", "-n", "120", "127.0.0.1"])
            .expect("spawned via the bridge");
        assert_eq!(
            is_in_global_job(&child),
            Some(true),
            "a bridge child must be assigned to the crash-cleanup job"
        );
        let _ = child.kill();
        let _ = child.wait();
    }
    #[test]
    fn killing_job_on_handle_close_terminates_assigned_child() {
        // Creating and dropping the job stands in for the parent process
        // terminating: the kernel closes the handle and KILL_ON_JOB_CLOSE fires.
        let job = JobObject::create().expect("job object could be created");
        let mut child = sleeper_command().spawn().expect("sleeper spawned");
        job.assign(&child).expect("child could be assigned to the job");
        assert!(
            child.try_wait().unwrap().is_none(),
            "the assigned child must be running before the handle closes"
        );

        drop(job);

        let deadline = Instant::now() + Duration::from_secs(15);
        let mut terminated = false;
        while Instant::now() < deadline {
            if child.try_wait().unwrap().is_some() {
                terminated = true;
                break;
            }
            std::thread::sleep(Duration::from_millis(100));
        }
        assert!(
            terminated,
            "closing the job handle must terminate the assigned child"
        );
    }

    /// Helper run as a *separate* process by the forced-termination test. It acts
    /// as a stand-in for the desktop application: it creates the process-wide
    /// job, spawns a long-running "engine" child and assigns it, records the
    /// child's pid, then waits to be killed.
    ///
    /// Ignored by default; invoked explicitly with `--ignored --exact`.
    #[test]
    #[ignore]
    fn zz_forced_parent_termination_helper() {
        let Ok(pidfile) = std::env::var("BIM_JOB_HELPER_PIDFILE") else {
            return;
        };
        let child = sleeper_command().spawn().expect("sleeper spawned");
        assign_child(&child);
        std::fs::write(&pidfile, child.id().to_string()).expect("pid file written");
        // Stay alive until the parent test force-kills this process.
        loop {
            std::thread::sleep(Duration::from_secs(1));
        }
    }

    /// True forced-parent-termination fixture.
    ///
    /// Spawns a helper process that owns a job and an assigned "engine" child,
    /// then *force-kills* the helper (`TerminateProcess`, exactly what an
    /// unexpected application termination is). The assigned child must die with
    /// it — no orphan may keep running.
    #[test]
    fn forced_parent_termination_kills_the_assigned_child() {
        let exe = std::env::current_exe().expect("current test executable path");
        let pidfile =
            std::env::temp_dir().join(format!("bim-job-{}.pid", std::process::id()));
        let _ = std::fs::remove_file(&pidfile);

        let mut helper = Command::new(exe)
            .args([
                "--ignored",
                "--exact",
                "job_object::tests::zz_forced_parent_termination_helper",
                "--nocapture",
            ])
            .env("BIM_JOB_HELPER_PIDFILE", &pidfile)
            .stdin(Stdio::null())
            .stdout(Stdio::null())
            .stderr(Stdio::null())
            .spawn()
            .expect("helper process spawned");

        // Wait for the helper to report its assigned child's pid.
        let mut engine_pid: Option<u32> = None;
        let deadline = Instant::now() + Duration::from_secs(30);
        while Instant::now() < deadline {
            if let Ok(text) = std::fs::read_to_string(&pidfile) {
                if let Ok(pid) = text.trim().parse::<u32>() {
                    if pid > 0 {
                        engine_pid = Some(pid);
                        break;
                    }
                }
            }
            std::thread::sleep(Duration::from_millis(100));
        }
        let engine_pid = engine_pid.unwrap_or_else(|| {
            let _ = helper.kill();
            panic!("helper never reported its assigned child pid");
        });
        assert!(
            process_alive(engine_pid),
            "the assigned engine child must be running before the forced termination"
        );

        // Forced termination of the parent (owner of the job handle).
        let _ = helper.kill();
        let _ = helper.wait();

        assert!(
            wait_until_dead(engine_pid, Duration::from_secs(20)),
            "an orphaned engine child survived the forced termination of its parent"
        );
        let _ = std::fs::remove_file(&pidfile);
    }
}
