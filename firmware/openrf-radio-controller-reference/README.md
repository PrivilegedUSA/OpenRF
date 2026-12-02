# OpenRF radio controller reference logic (not flashable firmware)

`ptt_guard.hpp` is a hardware-independent C++ safety-state model intended for a future dedicated controller. It does not configure GPIO, communicate with a radio, produce audio, or drive any outputs. `test_guard.cpp` exercises the model on a host computer. A true returned value is a simulated permission, not an RF indication. No app API calls this model.

Build the host test from the project root:

```sh
g++ -std=c++17 -Wall -Wextra -Werror firmware/openrf-radio-controller-reference/test_guard.cpp -o /tmp/openrf-radio-guard-test && /tmp/openrf-radio-guard-test
```

A physical, independently enforced transmit inhibit and watchdog are still required. No production pin assignments, component values, power ratings or radio module selection are approved. Do not connect the model to PTT. See `docs/HAM_HARDWARE_VALIDATION.md`.
