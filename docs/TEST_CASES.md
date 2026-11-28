# Test-case catalogue

All 176 automated tests live in `tests/` and run with `python3 -m pytest -v`.
The table lists the key cases; each row names the test that proves it.
Expected values are textbook results that can be checked by hand.

Type: **V** valid input · **I** invalid input · **B** boundary / edge case

| ID | Module | Type | Input / condition | Expected | Test function |
|---|---|---|---|---|---|
| T01 | Scheduler | V | P1(0,8) P2(1,4) P3(2,9) P4(3,5), FCFS | waits 0/7/10/18, avg 8.75 | `test_fcfs_classic_average_waiting` |
| T02 | Scheduler | V | same, SRTF | avg waiting 6.5 | `test_srtf_classic_average_waiting_is_6_5` |
| T03 | Scheduler | V | five processes at t=0 with priorities | order P2,P5,P1,P3,P4; avg 8.2 | `test_priority_non_preemptive_textbook` |
| T04 | Scheduler | V | RR, P arrives mid-slice | new arrival queued before preempted process | `test_round_robin_new_arrival_queues_before_preempted_process` |
| T05 | Scheduler | V | all algorithms, quantum 1/2/3/7 | turnaround = completion − arrival; every burst fully served; no gaps | `test_invariants_for_all_algorithms` |
| T06 | Scheduler | B | gap between arrivals | IDLE segment shown, CPU utilisation 33.3 % | `test_cpu_idle_gap_is_reported` |
| T07 | Scheduler | B | quantum larger than every burst | RR waits equal FCFS waits | `test_quantum_larger_than_every_burst_behaves_like_fcfs` |
| T08 | Scheduler | I | empty list, burst 0, negative arrival, text/float/bool numbers, duplicate pid, >200 processes | `InvalidInputError` | `test_invalid_process_rows_rejected`, `test_too_many_processes` |
| T09 | Scheduler | I | quantum 0, −2, "abc", 2.5 | `InvalidInputError` | `test_invalid_quantum` |
| T10 | Paging | V | 20-reference textbook string, 3 frames | FIFO 15, LRU 12, OPT 9 faults | `test_textbook_fault_counts` |
| T11 | Paging | V | 1,2,3,4,1,2,5,1,2,3,4,5 | FIFO 9 faults @3 frames, 10 @4 (Belady) | `test_belady_anomaly_for_fifo` |
| T12 | Paging | V | frames 1–7 | OPT ≤ FIFO and LRU for every frame count | `test_opt_is_never_worse_than_fifo_or_lru` |
| T13 | Paging | B | 1 frame / more frames than pages / one reference | 4 faults / only cold misses (3) / 1 fault | `test_single_frame_every_change_faults`, `test_more_frames_than_pages_only_cold_misses`, `test_single_reference` |
| T14 | Paging | I | [], negative page, text page, 0 or 65 frames, page 10000 | `InvalidInputError` | `test_invalid_page_input` |
| T15 | Allocation | V | partitions 100,500,200,300,600; requests 212,417,112,426 | first-fit & worst-fit fail the last request; best-fit places all | `test_first_fit_fails_last_request`, `test_best_fit_places_everything`, `test_worst_fit_fails_last_request` |
| T16 | Allocation | V | any strategy | used + free memory = total memory | `test_memory_is_conserved` |
| T17 | Allocation | B | exact fit; request larger than total memory | hole removed; failure not counted as fragmentation | `test_exact_fit_removes_hole`, `test_request_bigger_than_all_memory_is_not_fragmentation` |
| T18 | Deadlock | V | Banker's textbook state | safe sequence P1,P3,P4,P0,P2 | `test_textbook_safe_sequence` |
| T19 | Deadlock | V | P1(1,0,2) then P4(3,3,0) then P0(0,2,0) | granted → must wait → denied (unsafe) | `test_request_granted_when_safe`, `test_request_waits_when_resources_unavailable`, `test_request_denied_when_unsafe` |
| T20 | Deadlock | V | detection matrices | baseline: no deadlock · P2 asks +1 C: P1,P2,P3,P4 deadlocked | `test_detection_no_deadlock`, `test_detection_finds_deadlock` |
| T21 | Deadlock | I | request above remaining need; unknown process; wrong vector length; allocation > max; ragged matrices | `InvalidInputError` | `test_request_above_need_rejected`, `test_unknown_process`, `test_bad_request_vector`, `test_invalid_banker_data` |
| T22 | Disk | V | queue 98…67, head 53, 200 cylinders | 640 / 236 / 331 / 382 / 299 / 322 (FCFS/SSTF/SCAN/C-SCAN/LOOK/C-LOOK) | `test_known_totals` |
| T23 | Disk | B | request on cylinders 0 and 199; head on a request; duplicates | exact totals, zero cost | `test_boundary_cylinders`, `test_head_on_a_request_costs_nothing`, `test_duplicate_requests_allowed` |
| T24 | Disk | I | request 250 on 200-cylinder disk, head 200, empty queue, bad direction | `InvalidInputError` | `test_invalid_disk_input` |
| T25 | Files | I | missing file / malformed JSON (reports line and column) / binary garbage / directory | `DataFileError` | `test_missing_file`, `test_malformed_json_reports_line`, `test_binary_garbage` |
| T26 | Logging | V | run a scheduler | log line `timestamp \| LEVEL \| module \| message` written | `test_activity_log_is_written`, `test_log_lines_have_timestamp_level_module` |
| T27 | Analysis | V | full analysis | 8 PNG charts, CSV tables, `results.json`, ≥ 6 observations | `test_full_analysis_writes_all_evidence` |
| T28 | Bash | V | `gen_refs.sh 42 25 9` twice | identical output, 25 values in 0–9 | `test_genrefs_is_reproducible_and_in_range` |
| T29 | Bash | I | bad seed/count/max; `"1; touch /tmp/pwned"` | rejected, nothing executed | `test_genrefs_rejects_bad_arguments`, `test_shell_injection_is_not_possible` |
| T30 | Bash | B | malformed / negative-nice process lines; empty snapshot | bad lines skipped; empty → `BashBridgeError` | `test_parse_snapshot_skips_malformed_lines`, `test_empty_snapshot_rejected` |
| T31 | CLI | I | each module with a broken data file | `[ERROR]` message on stderr, exit code 2, no traceback | `test_bad_files_give_clean_error_and_exit_2` |
| T32 | CLI | V | menu: invalid option, scheduling, disk, exit | error shown, menu continues, ends with "Goodbye." | `test_menu_session_with_errors_and_clean_exit` |
| T33 | CLI | B | menu input ends early (EOF) | exits cleanly with code 0 | `test_menu_ends_cleanly_on_eof` |
