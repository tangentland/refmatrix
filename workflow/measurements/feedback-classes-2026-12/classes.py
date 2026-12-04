"""The draft feedback class map (26.10 D6 step 1): class slug, title, ranked feedback ids."""
CLASSES = [
    ("process", "Kinds of work", [
        "process_v2_four_kinds", "red_green_separate_for_src", "one_process_path_cut_queue",
        "ship_in_ask_mode_stop_replay_circling", "merge_on_go_velocity_rules",
        "lean_process_reset", "proportionate_process", "keep_red_and_green_separate_under_urgency",
        "go_no_go_before_the_cut", "one_full_suite_then_targeted"]),
    ("review", "Review and the lead's tests", [
        "bsd_ladder_code_by_consequence", "fixer_written_tests_get_changeset_bsd",
        "lead_writes_bug_fix_tests", "bug_fix_no_red_run", "bsd_r4_breaches_patterns_docs",
        "confirm_lite_reads_green_mutant_logs", "test_off_production_path_needs_a_path_test",
        "lead_tests_count_the_rigs_units", "repo_gate_before_persisting_reports",
        "bsd_iterate_before_surfacing", "follow_approval_pattern_wave01"]),
    ("ledgers", "Ledgers and the POP", [
        "ledgers_in_own_files", "pop_one_line_per_item", "plan_d_labels_are_valid_ids",
        "ldq_enter_pop_first", "pop_is_source_of_truth", "question_ids_are_the_pops_counter",
        "plan_decisions_are_questions", "track_questions_by_id",
        "triage_from_decisions_not_file_status", "pop_bugs_only_rows_archive"]),
    ("agents", "Dispatching and watching agents", [
        "every_dispatch_states_its_limits", "runner_lane_limit_plus_one",
        "usage_budget_lead_context", "spec_writer_on_opus", "planning_runs_on_fable",
        "idle_notification_can_predate_your_message",
        "check_the_log_when_an_agent_idles_on_a_background_run",
        "commit_amendments_in_agent_clones", "keep_utilization_watch_armed",
        "watch_loop_baselines_existing_files", "watch_loops_need_a_deadline"]),
    ("clones", "Clones and search scope", [
        "littlebig_permission_scope", "isolate_work_in_littlebig_clones",
        "shared_tree_no_branch_switch", "clone_cleanup_checks_live_agent_use",
        "review_clones_cannot_see_dev_tree_failures", "never_search_from_root",
        "private_tmp_claude_permission_scope", "fleet_discovery_known_list_no_tree_walk",
        "bdep_search_skip_frameworks"]),
    ("deploy", "Live stores and the deploy tree", [
        "subagents_read_only_on_live_stores", "store_calls_via_daemon",
        "deploy_tree_is_the_runtime", "deploy_tree_copy_only_under_grant",
        "rmx_binary_is_deploy", "refmatrix_dev_deploy_split", "push_from_dev_not_deploy",
        "backgrounded_cd_stays_in_subshell", "no_raw_prompts_in_public_repo",
        "external_calls_policy"]),
    ("services", "Restarting daemons, hub and hooks", [
        "restart_daemon_after_promote", "hub_restart_via_launchctl",
        "launchd_install_force_leaves_it_unloaded", "shutdown_fix_needs_a_second_restart",
        "mcp_server_reload_and_orphans", "hub_kickstart_orphan_pileup",
        "install_hooks_no_claude_reaps", "hook_exit_127_check_launcher_path",
        "daemon_call_retries_multiply_timeouts", "version_bust_ui_assets"]),
    ("tests", "Tests and gates that can fail", [
        "red_test_must_fail_at_head", "never_explain_away_a_failing_guard",
        "clean_corpus_hides_a_dead_gate", "green_tests_are_not_a_working_command",
        "verify_set_includes_repo_guards", "family_list_misses_generated_checks",
        "mutation_commit_must_hold_the_fix", "commit_before_mutation_revert",
        "mutation_must_fail_not_hang", "clear_pycache_after_mutation",
        "check_power_before_diagnosing_slow_lanes", "replace_running_scripts_atomically"]),
    ("evidence", "Evidence before claims", [
        "a_verification_is_an_identifier", "read_identifiers_at_write_time",
        "causal_story_before_evidence", "compare_failures_by_error_not_name",
        "read_the_gate_verdict_line", "measure_the_outcome_not_the_wall",
        "measure_the_path_users_run", "measure_slow_before_mechanism", "lsof_the_stuck_process",
        "verify_fix_reachable_from_master", "verify_memory_by_recall_not_get",
        "search_a_fragment_not_the_whole_message", "measurable_benefit_is_not_the_reason",
        "go_no_go_ranges_not_predrop", "measure_rmx_on_its_own_problem"]),
    ("design", "Loud failures, reuse, one path", [
        "errors_fail_loudly_on_the_console", "stm_capture_is_a_memory_path",
        "no_silent_failures", "main_path_must_exercise_core_mechanisms",
        "reuse_shared_stoplist", "prefer_existing_infra", "converge_repeated_shapes",
        "check_the_sibling_condition", "decay_never_loses_knowledge", "dry_run_match_real_cost"]),
    ("session", "Session state and capture", [
        "save_state_commit_adds_all", "save_state_includes_promote", "save_state_means_handoff",
        "recall_state_means_resume", "bind_capture_to_mandatory", "focus_note_no_backticks",
        "capture_reasoning_in_stm", "mcp_first_agent_stm", "task_reminder_gate_on_signal"]),
    ("injection", "Injection and retrieval", [
        "rule_placement_by_injection_event", "hook_text_is_paid_in_tokens",
        "injection_presentation_rules", "low_use_means_improve_not_drop",
        "operational_content_same_partition_not_skewing", "operational_content_not_in_graph",
        "generated_data_off_watched_tree", "rmxgrep_plain_env_is_standing",
        "grep_is_observed_not_answered", "rmxgrep_no_plain_escape", "rmxgrep_plain_escape",
        "rmx_first_retrieval"]),
]
