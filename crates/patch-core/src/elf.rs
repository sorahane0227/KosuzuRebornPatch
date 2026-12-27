use crate::error::{PatchError, Result};

const ET_DYN: u16 = 3;
const EM_AARCH64: u16 = 183;
const PT_LOAD: u32 = 1;
const PT_NOTE: u32 = 4;
const NT_GNU_BUILD_ID: u32 = 3;
const SHT_DYNSYM: u32 = 11;
const SHN_UNDEF: u16 = 0;

#[derive(Debug, Clone)]
pub struct ElfInfo {
    pub file_type: u16,
    pub machine: u16,
    pub build_id: Option<String>,
    pub has_executable_load: bool,
}

#[derive(Debug, Clone, Copy)]
struct Phdr {
    p_type: u32,
    p_flags: u32,
    p_offset: u64,
    p_vaddr: u64,
    p_filesz: u64,
    p_memsz: u64,
}

#[derive(Debug, Clone, Copy)]
struct Shdr {
    sh_type: u32,
    sh_offset: u64,
    sh_size: u64,
    sh_link: u32,
    sh_entsize: u64,
}

fn rd_u16(data: &[u8], off: usize) -> Result<u16> {
    data.get(off..off.checked_add(2).ok_or_else(|| PatchError::invalid("ELF offset overflow"))?)
        .map(|s| u16::from_le_bytes([s[0], s[1]]))
        .ok_or_else(|| PatchError::invalid("truncated ELF structure"))
}
fn rd_u32(data: &[u8], off: usize) -> Result<u32> {
    data.get(off..off.checked_add(4).ok_or_else(|| PatchError::invalid("ELF offset overflow"))?)
        .map(|s| u32::from_le_bytes([s[0], s[1], s[2], s[3]]))
        .ok_or_else(|| PatchError::invalid("truncated ELF structure"))
}
fn rd_u64(data: &[u8], off: usize) -> Result<u64> {
    data.get(off..off.checked_add(8).ok_or_else(|| PatchError::invalid("ELF offset overflow"))?)
        .map(|s| u64::from_le_bytes(s.try_into().unwrap()))
        .ok_or_else(|| PatchError::invalid("truncated ELF structure"))
}

fn as_usize(v: u64) -> Result<usize> {
    usize::try_from(v).map_err(|_| PatchError::invalid("ELF value exceeds host address space"))
}

fn check_elf_header(data: &[u8]) -> Result<(u64, u64, u16, usize)> {
    if data.len() < 64 { return Err(PatchError::invalid("ELF file too small")); }
    if &data[0..4] != b"\x7fELF" { return Err(PatchError::invalid("invalid ELF magic")); }
    if data[4] != 2 || data[5] != 1 || data[6] != 1 {
        return Err(PatchError::invalid("only little-endian ELF64 is supported"));
    }
    let e_type = rd_u16(data, 16)?;
    let _e_machine = rd_u16(data, 18)?;
    let e_version = rd_u32(data, 20)?;
    if e_version != 1 { return Err(PatchError::invalid("invalid ELF version")); }
    let e_phoff = rd_u64(data, 32)?;
    let e_shoff = rd_u64(data, 40)?;
    let e_phentsize = rd_u16(data, 54)?;
    let e_phnum = rd_u16(data, 56)?;
    let e_shentsize = rd_u16(data, 58)?;
    if e_phnum > 0 && e_phentsize != 56 { return Err(PatchError::invalid("unexpected ELF program header size")); }
    if e_shoff != 0 && e_shentsize != 64 { return Err(PatchError::invalid("unexpected ELF section header size")); }
    Ok((e_phoff, e_shoff, e_type, e_phnum as usize))
}

fn read_phdrs(data: &[u8], e_phoff: u64, phnum: usize) -> Result<Vec<Phdr>> {
    if phnum == 0 { return Ok(Vec::new()); }
    let base = as_usize(e_phoff)?;
    let total = phnum.checked_mul(56).ok_or_else(|| PatchError::invalid("ELF phdr table overflow"))?;
    let end = base.checked_add(total).ok_or_else(|| PatchError::invalid("ELF phdr table overflow"))?;
    if end > data.len() { return Err(PatchError::invalid("ELF program headers exceed file")); }
    let mut out = Vec::with_capacity(phnum);
    for i in 0..phnum {
        let o = base + i * 56;
        let p_type = rd_u32(data, o)?;
        let p_flags = rd_u32(data, o + 4)?;
        let p_offset = rd_u64(data, o + 8)?;
        let p_vaddr = rd_u64(data, o + 16)?;
        let p_filesz = rd_u64(data, o + 32)?;
        let p_memsz = rd_u64(data, o + 40)?;
        if p_type == PT_LOAD || p_type == PT_NOTE {
            let off = as_usize(p_offset)?;
            let sz = as_usize(p_filesz)?;
            let end = off.checked_add(sz).ok_or_else(|| PatchError::invalid("ELF segment overflow"))?;
            if end > data.len() { return Err(PatchError::invalid("ELF segment exceeds file")); }
            if p_type == PT_LOAD && p_filesz > p_memsz {
                return Err(PatchError::invalid("ELF load segment filesz exceeds memsz"));
            }
        }
        out.push(Phdr { p_type, p_flags, p_offset, p_vaddr, p_filesz, p_memsz });
    }
    Ok(out)
}

fn parse_build_id(data: &[u8], phdrs: &[Phdr]) -> Result<Option<String>> {
    for ph in phdrs.iter().filter(|p| p.p_type == PT_NOTE) {
        let start = as_usize(ph.p_offset)?;
        let size = as_usize(ph.p_filesz)?;
        let seg = &data[start..start + size];
        let mut off = 0usize;
        while off + 12 <= seg.len() {
            let namesz = rd_u32(seg, off)? as usize;
            let descsz = rd_u32(seg, off + 4)? as usize;
            let ntype = rd_u32(seg, off + 8)?;
            let name_off = off + 12;
            let name_padded = (namesz.checked_add(3).ok_or_else(|| PatchError::invalid("note overflow"))?) & !3usize;
            let desc_off = name_off.checked_add(name_padded).ok_or_else(|| PatchError::invalid("note overflow"))?;
            let desc_padded = (descsz.checked_add(3).ok_or_else(|| PatchError::invalid("note overflow"))?) & !3usize;
            let next = desc_off.checked_add(desc_padded).ok_or_else(|| PatchError::invalid("note overflow"))?;
            if name_off + name_padded > seg.len() || desc_off + desc_padded > seg.len() {
                return Err(PatchError::invalid("ELF PT_NOTE entry exceeds segment"));
            }
            if ntype == NT_GNU_BUILD_ID && namesz == 4 && &seg[name_off..name_off + 4] == b"GNU\0" {
                if descsz == 0 || descsz > 64 {
                    return Err(PatchError::invalid("invalid GNU build-id length"));
                }
                return Ok(Some(hex::encode(&seg[desc_off..desc_off + descsz])));
            }
            if next == 0 { break; }
            off = next;
        }
    }
    Ok(None)
}

fn parse_shdrs(data: &[u8], e_shoff: u64) -> Result<Vec<Shdr>> {
    if e_shoff == 0 { return Ok(Vec::new()); }
    let shnum = rd_u16(data, 60)? as usize;
    let base = as_usize(e_shoff)?;
    let total = shnum.checked_mul(64).ok_or_else(|| PatchError::invalid("ELF section table overflow"))?;
    let end = base.checked_add(total).ok_or_else(|| PatchError::invalid("ELF section table overflow"))?;
    if end > data.len() { return Err(PatchError::invalid("ELF section headers exceed file")); }
    let mut out = Vec::with_capacity(shnum);
    for i in 0..shnum {
        let o = base + i * 64;
        let sh_type = rd_u32(data, o + 4)?;
        let sh_offset = rd_u64(data, o + 24)?;
        let sh_size = rd_u64(data, o + 32)?;
        let sh_link = rd_u32(data, o + 40)?;
        let sh_entsize = rd_u64(data, o + 56)?;
        if sh_type != 8 { // SHT_NOBITS
            let off = as_usize(sh_offset)?;
            let sz = as_usize(sh_size)?;
            let e = off.checked_add(sz).ok_or_else(|| PatchError::invalid("ELF section overflow"))?;
            if e > data.len() { return Err(PatchError::invalid("ELF section exceeds file")); }
        }
        out.push(Shdr { sh_type, sh_offset, sh_size, sh_link, sh_entsize });
    }
    Ok(out)
}

pub fn inspect_elf(data: &[u8]) -> Result<ElfInfo> {
    let (e_phoff, e_shoff, file_type, phnum) = check_elf_header(data)?;
    let e_machine = rd_u16(data, 18)?;
    let phdrs = read_phdrs(data, e_phoff, phnum)?;
    let _ = parse_shdrs(data, e_shoff)?;
    let has_executable_load = phdrs.iter().any(|p| p.p_type == PT_LOAD && p.p_flags & 1 != 0 && p.p_filesz > 0 && p.p_memsz > 0);
    let build_id = parse_build_id(data, &phdrs)?;
    Ok(ElfInfo { file_type, machine: e_machine, build_id, has_executable_load })
}

/// Validates that `data` is an AArch64 shared object (ET_DYN) with executable code.
pub fn validate_aarch64_shared(data: &[u8], label: &str) -> Result<ElfInfo> {
    let info = inspect_elf(data).map_err(|e| PatchError::invalid(format!("{}: {}", label, e.message)))?;
    if info.file_type != ET_DYN || info.machine != EM_AARCH64 {
        return Err(PatchError::invalid(format!("{}: expected AArch64 ELF shared object", label)));
    }
    if !info.has_executable_load {
        return Err(PatchError::invalid(format!("{}: no executable PT_LOAD segment", label)));
    }
    Ok(info)
}

pub fn build_id(data: &[u8]) -> Result<Option<String>> {
    inspect_elf(data).map(|i| i.build_id)
}

pub fn bytes_at_rva<'a>(data: &'a [u8], rva: u64, len: usize) -> Result<Option<&'a [u8]>> {
    let (e_phoff, _, _, phnum) = check_elf_header(data)?;
    let phdrs = read_phdrs(data, e_phoff, phnum)?;
    let end_rva = rva.checked_add(len as u64).ok_or_else(|| PatchError::invalid("RVA overflow"))?;
    for p in phdrs.iter().filter(|p| p.p_type == PT_LOAD) {
        let p_end = p.p_vaddr.checked_add(p.p_filesz).ok_or_else(|| PatchError::invalid("segment overflow"))?;
        if rva >= p.p_vaddr && end_rva <= p_end {
            let file_off = as_usize(p.p_offset.checked_add(rva - p.p_vaddr).ok_or_else(|| PatchError::invalid("RVA mapping overflow"))?)?;
            return Ok(Some(&data[file_off..file_off + len]));
        }
    }
    Ok(None)
}

/// Finds the unique defined dynamic symbol named `name` and returns its st_value (RVA).
pub fn symbol_rva(data: &[u8], name: &str) -> Result<Option<u64>> {
    let (e_phoff, e_shoff, _, phnum) = check_elf_header(data)?;
    let _ = read_phdrs(data, e_phoff, phnum)?;
    let shdrs = parse_shdrs(data, e_shoff)?;
    let mut found: Option<u64> = None;
    for sh in &shdrs {
        if sh.sh_type != SHT_DYNSYM { continue; }
        if sh.sh_entsize != 24 {
            return Err(PatchError::invalid("unexpected .dynsym entry size"));
        }
        let strtab = *shdrs.get(sh.sh_link as usize).ok_or_else(|| PatchError::invalid("invalid .dynsym string table link"))?;
        let sym_off = as_usize(sh.sh_offset)?;
        let sym_size = as_usize(sh.sh_size)?;
        let str_off = as_usize(strtab.sh_offset)?;
        let str_size = as_usize(strtab.sh_size)?;
        if sym_size % 24 != 0 { return Err(PatchError::invalid("invalid .dynsym size")); }
        let strtab_bytes = &data[str_off..str_off + str_size];
        for i in 0..(sym_size / 24) {
            let o = sym_off + i * 24;
            let st_name = rd_u32(data, o)? as usize;
            if st_name >= strtab_bytes.len() { return Err(PatchError::invalid("dynamic symbol name out of bounds")); }
            let rest = &strtab_bytes[st_name..];
            let nul = rest.iter().position(|&b| b == 0).ok_or_else(|| PatchError::invalid("unterminated dynamic symbol name"))?;
            let sym_name = std::str::from_utf8(&rest[..nul]).map_err(|_| PatchError::invalid("invalid dynamic symbol name"))?;
            let st_shndx = rd_u16(data, o + 6)?;
            let st_value = rd_u64(data, o + 8)?;
            if sym_name == name && st_shndx != SHN_UNDEF && st_value != 0 {
                match found {
                    None => found = Some(st_value),
                    Some(v) if v == st_value => {}
                    Some(_) => return Err(PatchError::invalid(format!("ambiguous dynamic symbol {}", name))),
                }
            }
        }
    }
    Ok(found)
}

pub fn find_prologue_matches(data: &[u8], prologue: &[u32; 4]) -> Result<Vec<u64>> {
    let (e_phoff, _, _, phnum) = check_elf_header(data)?;
    let phdrs = read_phdrs(data, e_phoff, phnum)?;
    let needle: Vec<u8> = prologue.iter().flat_map(|w| w.to_le_bytes()).collect();
    let mut out = Vec::new();
    for p in phdrs.iter().filter(|p| p.p_type == PT_LOAD && p.p_flags & 1 != 0 && p.p_filesz >= 16) {
        let off = as_usize(p.p_offset)?;
        let size = as_usize(p.p_filesz)?;
        let seg = &data[off..off + size];
        let mut i = 0usize;
        while i + 16 <= seg.len() {
            if &seg[i..i + 16] == needle.as_slice() {
                out.push(p.p_vaddr.checked_add(i as u64).ok_or_else(|| PatchError::invalid("RVA overflow"))?);
            }
            i += 4;
        }
    }
    out.sort_unstable();
    out.dedup();
    Ok(out)
}

pub fn replace_unique_bytes(data: &[u8], from: &[u8], to: &[u8]) -> Result<Vec<u8>> {
    if from.is_empty() || from.len() != to.len() {
        return Err(PatchError::internal("invalid byte replacement request"));
    }
    let mut hits = Vec::new();
    let mut i = 0usize;
    while i + from.len() <= data.len() {
        if &data[i..i + from.len()] == from {
            hits.push(i);
            i += from.len();
        } else {
            i += 1;
        }
    }
    if hits.len() != 1 {
        return Err(PatchError::invalid(format!(
            "expected exactly one occurrence of byte pattern, found {}", hits.len())));
    }
    let mut out = data.to_vec();
    let pos = hits[0];
    out[pos..pos + to.len()].copy_from_slice(to);
    Ok(out)
}
