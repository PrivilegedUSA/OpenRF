// Hardware-independent reference safety logic. No pins, RF or peripheral access.
#pragma once
#include <cstdint>
namespace openrf {
struct Inputs {
    bool inhibit_released = false; // normally inhibited; physical circuit must fail closed
    bool interlock_ok = false;
    bool local_ptt = false;
    bool audio_ready = false;
};
class PttGuard {
public:
    static constexpr uint32_t lease_ms = 250;
    static constexpr uint32_t max_hold_ms = 30000;
    // A new session is never armed automatically after a reset/fault.
    bool arm(uint32_t now, const Inputs& in) {
        (void)now;
        disarm();
        if (!in.inhibit_released || !in.interlock_ok || in.local_ptt || !in.audio_ready) return false;
        armed_ = true; active_ = false; lease_valid_ = false; return true;
    }
    void disarm() { armed_ = active_ = lease_valid_ = false; }
    bool renew(uint32_t now, const Inputs& in) {
        tick(now,in);
        if (!armed_ || !in.local_ptt) return false;
        if (!active_) { start_ = now; active_ = true; }
        last_ = now; lease_valid_ = true; return true;
    }
    bool tick(uint32_t now, const Inputs& in) {
        if (!armed_) return false;
        if (!in.inhibit_released || !in.interlock_ok || !in.audio_ready) { disarm(); return false; }
        if (active_ && (uint32_t(now-last_) >= lease_ms || uint32_t(now-start_) >= max_hold_ms)) { disarm(); return false; }
        if (!in.local_ptt) { if(active_) disarm(); return false; }
        return active_ && lease_valid_;
    }
    bool armed() const { return armed_; }
private:
    bool armed_=false, active_=false, lease_valid_=false;
    uint32_t start_=0, last_=0;
};
}
