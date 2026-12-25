* Pad delay bench, DATA arcs: OUT -> PAD at 5/10/20 pF and PAD -> IN
* (issue #275).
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

* Input direction: DM=001, OE_N=1, INP_DIS=0, IB_MODE_SEL=0, VTRIP_SEL=0.
.subckt ipad in pad enh vccd vddio
Xp 0 0 0 0 0 0 0 vccd enh 0 vddio vccd vddio vddio 0 0 in nc_inh 0 vccd 0 pad e0 e1 ne 0 thi tlo vccd vccd vddio vddio vddio 0 0 0 0 vddio 0 sky130_fd_io__top_gpiov2
.ends ipad

* OUT stimulus: rise at 40 ns, fall at 70 ns; 20-80 % time 0.26 ns (full
* ramp 0.4333 ns), a grid point of the timing file's OUT slew index.
Vuout uout 0 DC 0 PULSE(0 1 40n 0.4333n 0.4333n 29.5667n 100n)
Bout out 0 V=v(uout)*v(vccd)
Xo5 out 0 pad5 enh vccd vddio opad
Co5 pad5 0 5p
Xo10 out 0 pad10 enh vccd vddio opad
Co10 pad10 0 10p
Xo20 out 0 pad20 enh vccd vddio opad
Co20 pad20 0 20p

* PAD -> IN: the pad is driven by a source (20-80 % time 1.0 ns, full ramp
* 1.6667 ns), so its delay does not depend on the 5/10/20 pF PAD load. IN
* carries 0.0519797 pF, a grid point of the timing file's IN load index.
Vuin uin 0 DC 0 PULSE(0 1 40n 1.6667n 1.6667n 28.3333n 100n)
Bpad padin 0 V=v(uin)*v(vddio)
Xi inr padin enh vccd vddio ipad
Ci inr 0 0.0519797p
