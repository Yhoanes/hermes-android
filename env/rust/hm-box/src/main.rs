mod daemon;
mod deb;
mod env_util;
mod fix_paths;
mod notify;
mod pkg;
mod shim;
mod vercmp;

use std::env;
use std::path::Path;
use std::process;

fn print_box_usage() {
    println!(
        "hm-box 0.3.1 -- Native Rust multicall toolkit for Hermes Agent Android\n\n\
         Applets:\n  \
           hm-box pkg <args...>         Fast parallel package manager (apt/pkg)\n  \
           hm-box daemon <args...>      Zero-Python background micro-daemon\n  \
           hm-box fix-paths [paths...]  Parallel SIMD Termux prefix rewriter\n  \
           hm-box notify <args...>      Android system notification bridge\n  \
           hm-box sync-bridges          Materialize runtime/bin tool shims\n  \
           hm-box shim <tool> [args...] Direct execve bionic environment shim\n  \
           hm-box --probe               Exit 0 immediately (capability probe)"
    );
}

fn dispatch_applet(applet: &str, args: &[String]) -> i32 {
    #[cfg(unix)]
    if applet != "shim" {
        shim::setup_bionic_env(&env_util::resolve_prefix());
    }
    match applet {
        "pkg" | "apt" | "apt-get" | "apt-cache" => pkg::run(args),
        "daemon" | "hm-daemon" => daemon::run(args),
        "fix-paths" | "hm-fix-paths" => fix_paths::run(args),
        "notify" | "hm-notify" => notify::run(args),
        "sync-bridges" => {
            let prefix = env_util::resolve_prefix();
            env_util::sync_runtime_bridges(&prefix);
            0
        }
        "shim" => {
            if let Some((tool, rest)) = args.split_first() {
                shim::exec_named(tool, rest)
            } else {
                1
            }
        }
        other => shim::exec_named(other, args),
    }
}

fn main() {
    let raw_args: Vec<String> = env::args().collect();
    let argv0 = raw_args.first().map(|s| s.as_str()).unwrap_or("hm-box");
    let invoked_name = Path::new(argv0)
        .file_name()
        .and_then(|s| s.to_str())
        .unwrap_or("hm-box");
    let stem = invoked_name.strip_suffix(".exe").unwrap_or(invoked_name);

    let code = if stem == "hm-box" {
        match raw_args.get(1).map(|s| s.as_str()) {
            None | Some("-h") | Some("--help") | Some("help") => {
                print_box_usage();
                0
            }
            Some("--probe") => 0,
            Some("-V") | Some("--version") | Some("version") => {
                println!("hm-box 0.3.1 (rust)");
                0
            }
            Some(sub) => dispatch_applet(sub, &raw_args[2..]),
        }
    } else {
        dispatch_applet(stem, &raw_args[1..])
    };

    process::exit(code);
}
