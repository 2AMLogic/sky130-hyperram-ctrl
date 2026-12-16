# 0015 Host integration with the v1 even-word register map

On 2026-12-12 the operator selected option (a) in attended round
`20261212-r38`, question `r37-q16` revision 2. This confirms the v1 register
contract in [0007](0007-register-space-even-words.md) for target-spec row 7.
[Operator resolution on PR #253](https://github.com/2AMLogic/sky130-hyperram-ctrl/pull/253#issuecomment-7658366674)

The Wishbone word address maps to an even CA word address. The host can read
ID0 and access CR0. It cannot read the second identification word ID1
(`0x001`) or access CR1 (`0x801`). Host software must identify and configure
the memory using the even words and board-supplied information.

On devices that report their refresh interval through CR1, software cannot
poll that status to lengthen bursts at lower temperatures. Use the worst-case
CS#-low limit for the deployment's temperature range. The catalog basis is
1.00 µs through +105 °C. Where CR1 would allow 4.00 µs through +85 °C, the
v1 default gives one quarter of that continuous CS#-low time. Long transfers
can require roughly four times as many transactions, each paying CA and
latency overhead. The exact count depends on burst length and overhead.
[Row 9 thermal and counter limits](0011-tcsm-thermal-basis.md)

Software also cannot select partial-array refresh or enter Hybrid Sleep on a
device that places those controls in CR1. Integrations requiring those modes,
ID1 discovery or dynamic CR1 refresh polling need a different host register
interface. Register layouts are device-dependent. The market comparison
documents these uses in Tables 12–13 of the part datasheet cited below.
[Infineon document 002-24692 Rev. *G, pp. 22–23](https://github.com/MJoergen/HyperRAM/tree/adeb1b645e2d1800249d77170d72a5bb2bce2bed/doc)
