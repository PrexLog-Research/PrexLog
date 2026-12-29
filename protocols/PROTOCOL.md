# Protocol

The following rules were fixed before the first full run of this design on the Loghub panel. Six earlier designs had been evaluated on the same panel.

**Inputs.** Sixteen complete Loghub files, members in archive order, blocks of 100,000 lines. A line feed is inserted only between members that lack one. `inputs.csv` records sizes and SHA-256 digests.

**Main comparison.** LogNexus with the threshold released for each file, four concurrent blocks, one worker per block. Three measures per file: archive ratio, encoding speed, and decoding speed from external process times. The criterion has four conditions: a strict win over the run on the same host in at least 44 of 48 pairs, a strict win in at least 44 pairs over both this run and the published value plus 0.0005, higher arithmetic means of all three measures, and a geometric mean ratio above one over the 48 pairs.

**Repetitions.** Three complete runs for files up to 192 MiB and one for larger files, with medians per measure. LogNexus on 16 cores, the Denum encoder, and raw LZMA2 run once per file. Alternating runs cover the smaller files and, for each larger file, three windows of four blocks that start at block floor(j(C-4)/4) for j = 1, 2, 3 and C blocks. Order is shuffled and balanced with fixed seeds.

**Recovery.** The decoder is a new process without access to the input. Restored bytes are compared with the input outside the timed region. LogNexus is checked with the token criterion of its authors and, separately, byte by byte.

**Selection controls.** `private`, `rigid`, `onesided`, and `icm` change the selection and share all other code. Their archive sizes form one family of four sign tests. `onesided` drops the condition on suppliers for the interface that a reader selects.

**Multiplicity.** Seven designs were evaluated on the Loghub panel up to and including PrexLog. `results/panel_tests.csv` lists the 21 sign-test p-values by rank and marks the three of PrexLog.

**Transfer.** LO2v2 was reserved in advance: the first 16,384 lines of the runs with rank floor(114 j / 15), j = 0..15. The sixteen inputs are runs of one system. After the main comparison, the TraceBench event files were assigned to 14 partitions by rank modulo 14. Partitions 0 and 7 had been used in development and are excluded.

**Accounting.** After the main comparison, all archives were decoded and refitted to count relations, exports, references, and table entries, and the selection was solved again at prices 0, 4, and 128. At price zero, the solution with the fewest second exports is reported. It is distinct from the encoded control `onesided`. These passes contribute no timing. A later pass over the archives of `bind` and `onesided` with the same decoder split the entries without a declared rule by option. It changed no program, archive, or earlier count.
