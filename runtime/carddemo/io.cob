       >>SOURCE FORMAT FREE
identification division.
program-id. ROSEIO.
environment division.
input-output section.
file-control.
    select accounts assign to ACCTFILE
        organization indexed access dynamic
        record key account-key file status fs-a.
    select references-file assign to XREFFILE
        organization indexed access dynamic
        record key reference-card
        alternate record key reference-account
        file status fs-x.
    select balances assign to TCATBALF
        organization indexed access dynamic
        record key balance-key file status fs-b.
    select rates assign to DISCGRP
        organization indexed access dynamic
        record key rate-key file status fs-r.
    select transactions assign to TRANFILE
        organization indexed access dynamic
        record key transaction-key file status fs-t.
    select daily-input assign to DALYTRAN
        organization sequential file status fs-d.
    select rejects assign to DALYREJS
        organization sequential file status fs-j.
    select system-transactions assign to SYSTRAN
        organization sequential file status fs-s.
    select fixture-input assign to FIXTURES
        organization line sequential file status fs-f.
data division.
file section.
fd accounts.
01 account-row.
   05 account-key pic 9(11).
   05 account-rest pic x(289).
fd references-file.
01 reference-row.
   05 reference-card pic x(16).
   05 reference-customer pic 9(9).
   05 reference-account pic 9(11).
   05 reference-rest pic x(14).
fd balances.
01 balance-row.
   05 balance-key.
      10 balance-account pic 9(11).
      10 balance-type pic x(2).
      10 balance-category pic 9(4).
   05 balance-rest pic x(33).
fd rates.
01 rate-row.
   05 rate-key pic x(16).
   05 rate-rest pic x(34).
fd transactions.
01 transaction-row.
   05 transaction-key pic x(16).
   05 transaction-rest pic x(334).
fd daily-input.
01 daily-row pic x(350).
fd rejects.
01 reject-row.
   05 rejected-input pic x(350).
   05 rejection-code pic 9(4).
   05 rejection-description pic x(76).
fd system-transactions.
01 system-row pic x(350).
fd fixture-input.
01 fixture-row pic x(1024).
working-storage section.
01 mode-name pic x(20).
01 eof-flag pic 9 value 0.
01 fs-a pic xx.
01 fs-x pic xx.
01 fs-b pic xx.
01 fs-r pic xx.
01 fs-t pic xx.
01 fs-d pic xx.
01 fs-j pic xx.
01 fs-s pic xx.
01 fs-f pic xx.
01 checked-status pic xx.
01 row-values.
   05 v pic x(128) occurs 10 times.
       >>SOURCE FORMAT FIXED
       COPY "CVACT01Y.cpy".
       COPY "CVACT03Y.cpy".
       COPY "CVTRA01Y.cpy".
       COPY "CVTRA02Y.cpy".
       COPY "CVTRA05Y.cpy".
       COPY "CVTRA06Y.cpy".
       >>SOURCE FORMAT FREE
procedure division.
    accept mode-name from command-line
    evaluate function trim(mode-name)
       when "seed" perform seed-files
       when "dump-post" perform dump-accounts perform dump-balances
           perform dump-transactions perform dump-rejects
       when "dump-interest" perform dump-accounts perform dump-balances
           perform dump-system
       when other display "HARNESS-ERROR|unknown mode"
           stop run returning 90
    end-evaluate
    stop run returning 0.
check-status.
    if checked-status not = "00"
       display "HARNESS-ERROR|file status|" checked-status
       stop run returning 91
    end-if.
seed-files.
    open output accounts
    move fs-a to checked-status perform check-status
    open output references-file
    move fs-x to checked-status perform check-status
    open output balances
    move fs-b to checked-status perform check-status
    open output rates
    move fs-r to checked-status perform check-status
    open output transactions
    move fs-t to checked-status perform check-status
    open output daily-input
    move fs-d to checked-status perform check-status
    open input fixture-input
    move fs-f to checked-status perform check-status
    perform until eof-flag = 1
       read fixture-input
          at end move 1 to eof-flag
          not at end perform seed-row
       end-read
    end-perform
    close fixture-input accounts references-file balances rates
          transactions daily-input.
seed-row.
    initialize row-values
    unstring fixture-row delimited by "|"
       into v(1) v(2) v(3) v(4) v(5) v(6) v(7) v(8) v(9) v(10)
    end-unstring
    evaluate v(1)
      when "A"
        initialize account-record
        move v(2) to acct-id
        move "Y" to acct-active-status
        compute acct-curr-bal = function numval(v(3))
        compute acct-credit-limit = function numval(v(4))
        compute acct-curr-cyc-credit = function numval(v(5))
        compute acct-curr-cyc-debit = function numval(v(6))
        move v(7) to acct-expiraion-date
        move v(8) to acct-group-id
        write account-row from account-record
        move fs-a to checked-status perform check-status
      when "X"
        initialize card-xref-record
        move v(2) to xref-card-num
        move v(3) to xref-cust-id
        move v(4) to xref-acct-id
        write reference-row from card-xref-record
        move fs-x to checked-status perform check-status
      when "B"
        initialize tran-cat-bal-record
        move v(2) to trancat-acct-id
        move v(3) to trancat-type-cd
        move v(4) to trancat-cd
        compute tran-cat-bal = function numval(v(5))
        write balance-row from tran-cat-bal-record
        move fs-b to checked-status perform check-status
      when "R"
        initialize dis-group-record
        move v(2) to dis-acct-group-id
        move v(3) to dis-tran-type-cd
        move v(4) to dis-tran-cat-cd
        compute dis-int-rate = function numval(v(5))
        write rate-row from dis-group-record
        move fs-r to checked-status perform check-status
      when "T"
        initialize tran-record
        move v(2) to tran-id
        move v(3) to tran-card-num
        compute tran-amt = function numval(v(4))
        move v(5) to tran-type-cd
        move v(6) to tran-cat-cd
        write transaction-row from tran-record
        move fs-t to checked-status perform check-status
      when "D"
        initialize dalytran-record
        move v(2) to dalytran-id
        move v(3) to dalytran-card-num
        compute dalytran-amt = function numval(v(4))
        move v(5) to dalytran-type-cd
        move v(6) to dalytran-cat-cd
        move "ROSE TEST" to dalytran-source
        move "Synthetic runtime fixture" to dalytran-desc
        move v(7) to dalytran-orig-ts
        write daily-row from dalytran-record
        move fs-d to checked-status perform check-status
      when other display "HARNESS-ERROR|unknown fixture type|" v(1)
        stop run returning 92
    end-evaluate.
dump-accounts.
    open input accounts
    move fs-a to checked-status perform check-status
    move 0 to eof-flag
    perform until eof-flag = 1
       read accounts next record into account-record
          at end move 1 to eof-flag
          not at end
            move fs-a to checked-status perform check-status
            display "A|" acct-id "|" acct-curr-bal "|"
                    acct-curr-cyc-credit "|" acct-curr-cyc-debit
       end-read
    end-perform
    close accounts.
dump-balances.
    open input balances
    move fs-b to checked-status perform check-status
    move 0 to eof-flag
    perform until eof-flag = 1
       read balances next record into tran-cat-bal-record
          at end move 1 to eof-flag
          not at end
            move fs-b to checked-status perform check-status
            display "B|" trancat-acct-id "|" trancat-type-cd "|"
                    trancat-cd "|" tran-cat-bal
       end-read
    end-perform
    close balances.
dump-transactions.
    open input transactions
    move fs-t to checked-status perform check-status
    move 0 to eof-flag
    perform until eof-flag = 1
       read transactions next record into tran-record
          at end move 1 to eof-flag
          not at end
            move fs-t to checked-status perform check-status
            perform display-transaction
       end-read
    end-perform
    close transactions.
display-transaction.
    display "T|" tran-id "|" tran-amt "|" tran-type-cd "|"
            tran-cat-cd "|" function trim(tran-source).
dump-rejects.
    open input rejects
    move fs-j to checked-status perform check-status
    move 0 to eof-flag
    perform until eof-flag = 1
       read rejects
          at end move 1 to eof-flag
          not at end
            move fs-j to checked-status perform check-status
            display "J|" rejection-code "|"
                    function trim(rejection-description)
       end-read
    end-perform
    close rejects.
dump-system.
    open input system-transactions
    move fs-s to checked-status perform check-status
    move 0 to eof-flag
    perform until eof-flag = 1
       read system-transactions into tran-record
          at end move 1 to eof-flag
          not at end
            move fs-s to checked-status perform check-status
            perform display-transaction
       end-read
    end-perform
    close system-transactions.
