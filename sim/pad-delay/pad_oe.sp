* Pad delay bench, OUTPUT ENABLE / DISABLE arcs: OE_N -> PAD at 5/10/20 pF
* (issue #275). A Hi-Z pad on a pure capacitance holds its voltage, so every
* instance has a 1 kohm termination to the rail OPPOSITE the driven level:
* "hi" drives 1 with the resistor to ground, "lo" drives 0 with the resistor
* to vddio. Enable = OE_N -> 50 % of vddio. Disable = OE_N -> the pad leaving
* the driven level past 80 % (hi) or 20 % (lo) of vddio; it includes the
* termination's own RC and is a bench figure, not a pad property.
*
* Device under test: sky130_fd_io__top_gpiov2, the FOUNDRY STAND-IN pad (not
* the I/O ring's own cell), from the PDK's schematic SPICE view. No layout
* parasitics beyond what that view contains. A klt sim circuit BODY (no
* .control, no .end). Control ties follow sim/pad-sta/records/RECORD.md
* "Assumptions stated" item 2; high-voltage (_H) controls tie to the vddio
* rail, low-voltage controls to vccd. ENABLE_H is ramped up at 5 ns instead
* of held high from t=0, so the pad's control latches are set by a defined
* power-up edge.
.include $PDK_ROOT/sky130A/libs.ref/sky130_fd_io/spice/sky130_fd_io.spice

* Rails. corners.units[].supply_v alters these two DC sources per corner.
Vccd vccd 0 DC 1.80
Vddio vddio 0 DC 3.30

* Unit-amplitude timing sources, scaled to the corner's rails by B-sources.
Vuenh uenh 0 DC 0 PWL(0 0 5n 0 6n 1)
Benh enh 0 V=v(uenh)*v(vddio)

* Output direction: DM=110, SLOW=0, INP_DIS=1. OE_N is a port.
.subckt opad out oe_n pad enh vccd vddio
Xp 0 0 0 0 0 vccd vccd 0 enh 0 vddio vccd vddio vddio 0 0 nc_in nc_inh vccd oe_n out pad e0 e1 ne 0 thi tlo vccd vccd vddio vddio vddio 0 0 0 0 vddio 0 sky130_fd_io__top_gpiov2
.ends opad

* OE_N: high (disabled) from t=0, low (enable) at 40 ns, high (disable) at
* 70 ns; 20-80 % time 0.26 ns.
Vuoe uoe 0 DC 1 PULSE(1 0 40n 0.4333n 0.4333n 29.5667n 100n)
Boe oe_n 0 V=v(uoe)*v(vccd)
Xh5 vccd oe_n hi5 enh vccd vddio opad
Ch5 hi5 0 5p
Rh5 hi5 0 1k
Xl5 0 oe_n lo5 enh vccd vddio opad
Cl5 lo5 0 5p
Rl5 lo5 vddio 1k
Xh10 vccd oe_n hi10 enh vccd vddio opad
Ch10 hi10 0 10p
Rh10 hi10 0 1k
Xl10 0 oe_n lo10 enh vccd vddio opad
Cl10 lo10 0 10p
Rl10 lo10 vddio 1k
Xh20 vccd oe_n hi20 enh vccd vddio opad
Ch20 hi20 0 20p
Rh20 hi20 0 1k
Xl20 0 oe_n lo20 enh vccd vddio opad
Cl20 lo20 0 20p
Rl20 lo20 vddio 1k
