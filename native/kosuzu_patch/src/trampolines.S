// Static AArch64 trampolines for the fixed Stage 1 hook targets.
// Each stub executes the first four instructions copied from the target
// prologue (validated at runtime before patch installation) and then jumps
// to target + 16 through a writable hidden pointer.
    .text

    .hidden kp_ret_string
    .hidden kp_ret_sb
    .hidden kp_ret_char
    .hidden kp_ret_getmsg

    .global kp_tramp_string
    .type kp_tramp_string, %function
kp_tramp_string:
    sub sp, sp, #0x50
    stp x29, x30, [sp, #0x10]
    stp x24, x23, [sp, #0x20]
    stp x22, x21, [sp, #0x30]
    adrp x17, kp_ret_string
    ldr x17, [x17, :lo12:kp_ret_string]
    br x17

    .global kp_tramp_sb
    .type kp_tramp_sb, %function
kp_tramp_sb:
    sub sp, sp, #0x50
    stp x29, x30, [sp, #0x10]
    stp x24, x23, [sp, #0x20]
    stp x22, x21, [sp, #0x30]
    adrp x17, kp_ret_sb
    ldr x17, [x17, :lo12:kp_ret_sb]
    br x17

    .global kp_tramp_char
    .type kp_tramp_char, %function
kp_tramp_char:
    sub sp, sp, #0x60
    stp x29, x30, [sp, #0x10]
    stp x26, x25, [sp, #0x20]
    stp x24, x23, [sp, #0x30]
    adrp x17, kp_ret_char
    ldr x17, [x17, :lo12:kp_ret_char]
    br x17

    .global kp_tramp_getmsg
    .type kp_tramp_getmsg, %function
kp_tramp_getmsg:
    sub sp, sp, #0x40
    stp x29, x30, [sp, #0x10]
    stp x22, x21, [sp, #0x20]
    stp x20, x19, [sp, #0x30]
    adrp x17, kp_ret_getmsg
    ldr x17, [x17, :lo12:kp_ret_getmsg]
    br x17

    .section .note.GNU-stack,"",%progbits
