#include "ptt_guard.hpp"
#include <cassert>
#include <iostream>
using openrf::Inputs; using openrf::PttGuard;
int main() {
    PttGuard g; Inputs in;
    assert(!g.tick(0,in)); assert(!g.arm(0,in));
    in={true,true,false,true}; assert(g.arm(1,in)); assert(!g.tick(1,in));
    in.local_ptt=true; assert(!g.tick(2,in)); assert(g.renew(2,in)); assert(g.tick(2,in));
    assert(g.tick(251,in)); assert(!g.tick(252,in)); assert(!g.armed()); assert(!g.renew(253,in));
    assert(!g.arm(254,in)); in.local_ptt=false; assert(g.arm(255,in));
    in.local_ptt=true; assert(g.renew(256,in)); in.local_ptt=false; assert(!g.tick(257,in)); assert(!g.armed());
    assert(g.arm(300,in)); in.local_ptt=true; assert(g.renew(301,in)); in.interlock_ok=false; assert(!g.tick(302,in)); assert(!g.armed());
    in={true,true,false,true}; assert(g.arm(1000,in)); in.local_ptt=true; assert(g.renew(1001,in));
    for(uint32_t t=1101;t<31001;t+=100) assert(g.renew(t,in));
    assert(!g.renew(31001,in)); assert(!g.armed());
    in={true,true,false,true}; assert(g.arm(0xffffff00u,in)); in.local_ptt=true; assert(g.renew(0xffffff80u,in)); assert(g.tick(0x10u,in)); assert(!g.tick(0x80u,in));
    in={true,true,false,true}; assert(g.arm(0,in)); in.local_ptt=true; assert(g.renew(1,in)); in.audio_ready=false; assert(!g.tick(2,in));
    in={true,true,false,true}; assert(g.arm(3,in)); in.local_ptt=true; assert(g.renew(4,in)); in.inhibit_released=false; assert(!g.tick(5,in));
    PttGuard reboot; assert(!reboot.tick(0,{true,true,true,true}));
    std::cout << "PASS controller reference guard: default inhibit, lease, release, interlock, max hold, wrap, reboot\n";
}
