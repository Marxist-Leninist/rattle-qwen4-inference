.intel_syntax noprefix
.text
.p2align 4
.global iq4_value_win64
.global iq4_value_win64_end
.global iq4_payload
iq4_value_win64:
    push rdi
    sub rsp,32
    mov rdi,rcx
    movaps xmm0,xmm1
    call iq4_payload
    add rsp,32
    pop rdi
    ret
iq4_value_win64_end:
.p2align 4
iq4_payload:
    .incbin "iq4.bin"
.section .xdata,"a"
.balign 4
.global iq4_unwind
iq4_unwind:
    .byte 1,5,2,0,5,0x32,1,0x70
.section .pdata,"a"
.balign 4
    .zero 12
.section .note.GNU-stack,"",@progbits
