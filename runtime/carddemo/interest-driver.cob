       >>SOURCE FORMAT FREE
identification division.
program-id. ROSEINTEREST.
data division.
working-storage section.
01 external-parms.
   05 parm-length pic s9(4) comp value 10.
   05 parm-date pic x(10) value "2026111000".
01 saved-return-code binary-long.
procedure division.
    call "CBACT04C" using external-parms
    move return-code to saved-return-code
    stop run returning saved-return-code.
