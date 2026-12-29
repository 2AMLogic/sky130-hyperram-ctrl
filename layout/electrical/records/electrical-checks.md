# Electrical-limit violation classification (issue #173)

Tool-written record rendered by `layout/electrical/classify.py` from the `klt sta` DEF+SPEF response (`records/sta-response.json`) and each corner's engine stdout (`records/opensta-<corner>.log`). OpenROAD 26Q4-5064-g53b84b1bfd, klt 0.9.2. Limits are the liberty's own, as reported by the tool; nothing here is hand-typed.

Parasitics model: committed SPEF. The place-and-route sweep's counts (global-routing-estimated parasitics) are quoted side by side and are a different measurement of the same routed geometry. Repair jobs collect P&R stdout by invocation ID in `pnr-engine-logs.tar.gz`. [Historical P&R evidence gap #179](https://github.com/2AMLogic/sky130-hyperram-ctrl/issues/179).

| Corner | P&R max-tran / max-cap | SPEF max-tran rows (nets) | SPEF max-cap rows (nets) | classes |
|---|---|---|---|---|
| `ff_100C_1v65` | 0 / 0 | 0 (0) | 0 (0) | - |
| `ff_100C_1v95` | 0 / 0 | 0 (0) | 0 (0) | - |
| `ff_n40C_1v56` | 0 / 0 | 139 (4) | 3 (3) | reset-distribution:139 |
| `ff_n40C_1v65` | 0 / 0 | 59 (2) | 2 (2) | reset-distribution:59 |
| `ff_n40C_1v76` | 0 / 0 | 0 (0) | 0 (0) | - |
| `ff_n40C_1v95` | 0 / 0 | 0 (0) | 0 (0) | - |
| `ss_100C_1v40` | 0 / 0 | 0 (0) | 0 (0) | - |
| `ss_100C_1v60` | 372 / 10 | 475 (15) | 15 (15) | control-fanout:60, enable-fanout:18, reset-distribution:382, weak-driver:15 |
| `ss_n40C_1v28` | 396 / 12 | 460 (17) | 15 (15) | control-fanout:55, reset-distribution:382, weak-driver:23 |
| `ss_n40C_1v35` | 0 / 0 | 0 (0) | 0 (0) | - |
| `ss_n40C_1v40` | 0 / 0 | 0 (0) | 0 (0) | - |
| `ss_n40C_1v44` | 0 / 0 | 0 (0) | 0 (0) | - |
| `ss_n40C_1v60` | 576 / 18 | 615 (24) | 24 (24) | control-fanout:142, enable-fanout:69, reset-distribution:382, weak-driver:22 |
| `ss_n40C_1v76` | 372 / 10 | 449 (13) | 12 (12) | control-fanout:60, reset-distribution:382, weak-driver:7 |
| `tt_025C_1v80` | 0 / 0 | 59 (2) | 2 (2) | reset-distribution:59 |
| `tt_100C_1v80` | 0 / 0 | 0 (0) | 0 (0) | - |

## Violating nets (union over corners)

| Net | Class | Driver | Origin | Sinks | Worst slew (corner, value/limit ns) | Worst cap (corner, value/limit pF) |
|---|---|---|---|---|---|---|
| `_122_` | control-fanout | nor3b_4 `_168_` | netlist | 17 | `ss_n40C_1v28` 5.406/4.985 | `ss_n40C_1v60` 0.071/0.062 |
| `net10` | reset-distribution | buf_2 `fanout10` | pnr-inserted | 50 | `ss_n40C_1v28` 7.083/5.000 | `ss_n40C_1v60` 0.260/0.149 |
| `net12` | reset-distribution | clkdlybuf4s50_1 `fanout12` | pnr-inserted | 29 | `ss_n40C_1v28` 8.499/5.000 | `ss_n40C_1v60` 0.155/0.074 |
| `net4` | reset-distribution | buf_2 `fanout4` | pnr-inserted | 50 | `ss_n40C_1v28` 6.912/5.000 | `ss_n40C_1v60` 0.254/0.149 |
| `net5` | reset-distribution | clkdlybuf4s50_1 `fanout5` | pnr-inserted | 29 | `ss_n40C_1v28` 7.951/5.000 | `ss_n40C_1v60` 0.147/0.074 |
| `net6` | reset-distribution | clkbuf_2 `fanout6` | pnr-inserted | 37 | `ss_n40C_1v28` 5.578/5.000 | `ss_n40C_1v60` 0.188/0.137 |
| `net7` | reset-distribution | clkdlybuf4s50_1 `fanout7` | pnr-inserted | 28 | `ss_n40C_1v28` 8.489/5.000 | `ss_n40C_1v60` 0.153/0.074 |
| `net8` | reset-distribution | buf_2 `fanout8` | pnr-inserted | 50 | `ss_n40C_1v28` 6.819/5.000 | `ss_n40C_1v60` 0.251/0.149 |
| `net9` | reset-distribution | buf_2 `fanout9` | pnr-inserted | 50 | `ss_n40C_1v28` 6.878/5.000 | `ss_n40C_1v60` 0.254/0.149 |
| `rd_ack` | control-fanout | nor3_1 `u_fsm/_1569_` | pnr-inserted | 8 | `ss_n40C_1v28` 5.557/4.959 | `ss_n40C_1v60` 0.025/0.021 |
| `rd_flush` | weak-driver | o21ai_0 `u_fsm/_1731_` | pnr-inserted | 6 | `ss_n40C_1v60` 1.593/1.463 | `ss_n40C_1v60` 0.024/0.022 |
| `u_cap/_005_` | enable-fanout | and3_1 `u_cap/_630_` | netlist | 16 | `ss_n40C_1v60` 1.707/1.500 | `ss_n40C_1v60` 0.089/0.078 |
| `u_cap/_006_` | enable-fanout | and3_1 `u_cap/_627_` | netlist | 16 | `ss_n40C_1v60` 1.722/1.500 | `ss_n40C_1v60` 0.090/0.078 |
| `u_cap/_007_` | enable-fanout | and3_1 `u_cap/_629_` | netlist | 16 | `ss_n40C_1v60` 1.723/1.500 | `ss_n40C_1v60` 0.090/0.078 |
| `u_cap/_008_` | enable-fanout | and3_1 `u_cap/_623_` | netlist | 17 | `ss_n40C_1v60` 1.876/1.500 | `ss_n40C_1v60` 0.099/0.078 |
| `u_cap/_255_` | control-fanout | nand2_1 `u_cap/_512_` | netlist | 22 | `ss_n40C_1v60` 1.656/1.498 | `ss_n40C_1v60` 0.089/0.080 |
| `u_fsm/_0696_` | control-fanout | nor2_1 `u_fsm/_1149_` | pnr-inserted | 15 | `ss_n40C_1v28` 7.016/4.942 | `ss_n40C_1v60` 0.063/0.038 |
| `u_fsm/_0699_` | control-fanout | nor3_1 `u_fsm/_1152_` | pnr-inserted | 11 | `ss_n40C_1v28` 9.550/4.959 | `ss_n40C_1v60` 0.045/0.021 |
| `u_fsm/_0738_` | control-fanout | or3_1 `u_fsm/_1207_` | pnr-inserted | 31 | `ss_n40C_1v60` 1.988/1.500 | `ss_n40C_1v60` 0.109/0.081 |
| `u_fsm/_0739_` | weak-driver | nor4_1 `u_fsm/_1208_` | pnr-inserted | 6 | `ss_n40C_1v28` 7.350/4.889 | `ss_n40C_1v28` 0.020/0.012 |
| `u_fsm/_0833_` | weak-driver | nor4_1 `u_fsm/_1317_` | pnr-inserted | 3 | `ss_n40C_1v28` 4.980/4.889 | - |
| `u_fsm/_0844_` | control-fanout | nor2b_1 `u_fsm/_1328_` | pnr-inserted | 8 | `ss_n40C_1v60` 1.532/1.485 | `ss_n40C_1v60` 0.037/0.036 |
| `u_fsm/_0853_` | weak-driver | o21ai_0 `u_fsm/_1337_` | pnr-inserted | 7 | `ss_n40C_1v28` 5.922/4.996 | `ss_n40C_1v60` 0.028/0.022 |
| `u_fsm/_0880_` | control-fanout | nand2_1 `u_fsm/_1367_` | pnr-inserted | 22 | `ss_n40C_1v60` 1.559/1.498 | `ss_n40C_1v60` 0.084/0.080 |
| `u_fsm/net11` | reset-distribution | buf_2 `u_fsm/fanout11` | pnr-inserted | 50 | `ss_n40C_1v28` 7.327/5.000 | `ss_n40C_1v60` 0.269/0.149 |
