       >>SOURCE FORMAT FREE
identification division.
program-id. CEE3ABD.
data division.
linkage section.
01 abend-code pic s9(9) binary.
01 abend-timing pic s9(9) binary.
procedure division using abend-code abend-timing.
    display "HARNESS-ABEND|CEE3ABD|" abend-code "|" abend-timing
    stop run returning 12.
