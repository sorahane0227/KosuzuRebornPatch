use std::fmt;

/// Stable error classes mapped to documented CLI exit codes.
#[derive(Debug, Clone, Copy, PartialEq, Eq)]
pub enum ErrorKind {
    Io,
    InvalidInput,
    Unsupported,
    Integrity,
    Key,
    Internal,
}

impl ErrorKind {
    pub fn code(self) -> &'static str {
        match self {
            ErrorKind::Io => "io_error",
            ErrorKind::InvalidInput => "invalid_input",
            ErrorKind::Unsupported => "unsupported_target",
            ErrorKind::Integrity => "integrity_failure",
            ErrorKind::Key => "key_error",
            ErrorKind::Internal => "internal_error",
        }
    }

    pub fn exit_code(self) -> i32 {
        match self {
            ErrorKind::Io | ErrorKind::Internal => 1,
            ErrorKind::Unsupported => 3,
            ErrorKind::Integrity => 4,
            ErrorKind::InvalidInput => 5,
            ErrorKind::Key => 6,
        }
    }
}

#[derive(Debug, Clone)]
pub struct PatchError {
    pub kind: ErrorKind,
    pub message: String,
}

impl PatchError {
    pub fn new(kind: ErrorKind, message: impl Into<String>) -> Self {
        Self { kind, message: message.into() }
    }
    pub fn io(message: impl Into<String>) -> Self { Self::new(ErrorKind::Io, message) }
    pub fn invalid(message: impl Into<String>) -> Self { Self::new(ErrorKind::InvalidInput, message) }
    pub fn unsupported(message: impl Into<String>) -> Self { Self::new(ErrorKind::Unsupported, message) }
    pub fn integrity(message: impl Into<String>) -> Self { Self::new(ErrorKind::Integrity, message) }
    pub fn key(message: impl Into<String>) -> Self { Self::new(ErrorKind::Key, message) }
    pub fn internal(message: impl Into<String>) -> Self { Self::new(ErrorKind::Internal, message) }
    pub fn exit_code(&self) -> i32 { self.kind.exit_code() }
    pub fn code(&self) -> &'static str { self.kind.code() }
}

impl fmt::Display for PatchError {
    fn fmt(&self, f: &mut fmt::Formatter<'_>) -> fmt::Result {
        write!(f, "{}", self.message)
    }
}

impl std::error::Error for PatchError {}

impl From<std::io::Error> for PatchError {
    fn from(e: std::io::Error) -> Self {
        Self::io(e.to_string())
    }
}

pub type Result<T> = std::result::Result<T, PatchError>;
