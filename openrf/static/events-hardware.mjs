// Feature-specific event registration; no evaluation-time side effects.

export function bindHardwareEvents(){
// Event source start: bindHardwareEvents
$('usb-sensor-probe').addEventListener('click',()=>runAction(()=>runSerialSensor(false)));
$('usb-sensor-capture').addEventListener('click',()=>runAction(()=>runSerialSensor(true)));
$('hardware-readiness-export').addEventListener('click', downloadHardwareReadiness);
$('refresh-hardware').addEventListener('click',()=>runAction(async()=>{
  const [hardware, registry, diagnostics, readiness, hardwareManager] = await Promise.all([
    api('/api/hardware'), api('/api/sensors'), api('/api/sensors/diagnostics'), api('/api/hardware/readiness'), api('/api/hardware/manager')
  ]);
  state.hardware = hardware; state.sensors = registry.sensors;
  state.serialTransport = registry.serial_transport; state.diagnostics = diagnostics;
  state.readiness = readiness; state.hardwareManager = hardwareManager;
  renderHardware(); renderHardwareManager(); renderSensorRegistry(); renderSerialPorts(); renderHardwareReadiness();
  flash('Read-only Linux hardware inventory and diagnostics refreshed. No RF scan started.');
}));
// Event source end: bindHardwareEvents
}
