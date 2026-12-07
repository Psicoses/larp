//! Lines for the console that cannot fail.
//!
//! The standard `println!` and `eprintln!` panic when the write fails: a
//! launcher that closed its end of the pipe, or a log file on a disk that
//! filled up (the pipeline cache grows by gigabytes). Most of our lines
//! are said from hooks the title calls, which cannot unwind, so that
//! panic ended the game (`failed printing to stdout`, then `panic in a
//! function that cannot unwind`). A line that cannot be written is not
//! worth the run: here it is dropped.
//!
//! The crates that run beside the title define `println!` and `eprintln!`
//! of their own over [`stdout`] and [`stderr`], so every line they say
//! goes through here.

use std::fmt::Arguments;
use std::io::Write;

/// `line` and a line end to `to`, in one write; a failure is dropped.
pub fn line(to: &mut impl Write, line: Arguments<'_>) {
    let _ = to.write_all(format!("{line}\n").as_bytes());
}

/// A line to the standard output, as `println!` writes it, without its
/// panic when the write fails.
pub fn stdout(line_: Arguments<'_>) {
    line(&mut std::io::stdout().lock(), line_);
}

/// A line to the standard error, as `eprintln!` writes it, without its
/// panic when the write fails.
pub fn stderr(line_: Arguments<'_>) {
    line(&mut std::io::stderr().lock(), line_);
}

#[cfg(test)]
mod tests {
    use super::line;
    use std::io::{Error, ErrorKind, Write};

    /// A pipe whose reader is gone, or a file on a full disk.
    struct Closed;

    impl Write for Closed {
        fn write(&mut self, _: &[u8]) -> std::io::Result<usize> {
            Err(Error::new(ErrorKind::BrokenPipe, "the pipe is being closed"))
        }
        fn flush(&mut self) -> std::io::Result<()> {
            Err(Error::new(ErrorKind::BrokenPipe, "the pipe is being closed"))
        }
    }

    /// `writeln!(..).unwrap()`, what `println!` amounts to, panics on such
    /// a writer; a line said here is dropped and the caller goes on.
    #[test]
    fn a_line_that_cannot_be_written_is_dropped() {
        assert!(std::panic::catch_unwind(|| writeln!(Closed, "settings menu: {}", 1).unwrap()).is_err());
        line(&mut Closed, format_args!("settings menu: {}", 1));
    }

    /// A line goes out whole, with its line end, in one write: lines of
    /// two threads do not mix.
    #[test]
    fn a_line_is_one_write_with_its_line_end() {
        struct Writes(Vec<Vec<u8>>);
        impl Write for Writes {
            fn write(&mut self, bytes: &[u8]) -> std::io::Result<usize> {
                self.0.push(bytes.to_vec());
                Ok(bytes.len())
            }
            fn flush(&mut self) -> std::io::Result<()> {
                Ok(())
            }
        }
        let mut to = Writes(Vec::new());
        line(&mut to, format_args!("console        {}", "Series S"));
        line(&mut to, format_args!(""));
        assert_eq!(to.0, [b"console        Series S\n".to_vec(), b"\n".to_vec()]);
    }
}
