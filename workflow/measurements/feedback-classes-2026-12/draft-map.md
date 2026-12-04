---
gmd: "0.1"
id: feedback-classes-draft-2026-12
title: "Draft feedback class map (26.10 D6 step 1): ids and class names only"
tags: [measurement, memory-index, feedback, class-map]
metadata:
  node_type: measurement
  created: 2026-12-04
  author: draft-2610 (ch-builder)
  base: 2f7def6b
---

# Feedback classes: every feedback rule, ranked within its class {#root}

Every feedback memory in exactly one class, superseded ones too; within a class a rule ranks above any rule it `amends` or `supersedes` (task 26.10 D1, Q195: no rank rule across classes). `MEMORY.md` renders one line per class from this file (`memory_index.CLASS_MAPS["feedback"]`); a lesson shows its memory's hook (Q188). {#lead}

## Kinds of work {#process}

- [[feedback_process_v2_four_kinds]]
- [[feedback_red_green_separate_for_src]]
- [[feedback_one_process_path_cut_queue]]
- [[feedback_ship_in_ask_mode_stop_replay_circling]]
- [[feedback_merge_on_go_velocity_rules]]
- [[feedback_lean_process_reset]]
- [[feedback_proportionate_process]]
- [[feedback_keep_red_and_green_separate_under_urgency]]
- [[feedback_go_no_go_before_the_cut]]
- [[feedback_one_full_suite_then_targeted]]

## Review and the lead's tests {#review}

- [[feedback_bsd_ladder_code_by_consequence]]
- [[feedback_fixer_written_tests_get_changeset_bsd]]
- [[feedback_lead_writes_bug_fix_tests]]
- [[feedback_bug_fix_no_red_run]]
- [[feedback_bsd_r4_breaches_patterns_docs]]
- [[feedback_confirm_lite_reads_green_mutant_logs]]
- [[feedback_test_off_production_path_needs_a_path_test]]
- [[feedback_lead_tests_count_the_rigs_units]]
- [[feedback_repo_gate_before_persisting_reports]]
- [[feedback_bsd_iterate_before_surfacing]]
- [[feedback_follow_approval_pattern_wave01]]

## Ledgers and the POP {#ledgers}

- [[feedback_ledgers_in_own_files]]
- [[feedback_pop_one_line_per_item]]
- [[feedback_plan_d_labels_are_valid_ids]]
- [[feedback_ldq_enter_pop_first]]
- [[feedback_pop_is_source_of_truth]]
- [[feedback_question_ids_are_the_pops_counter]]
- [[feedback_plan_decisions_are_questions]]
- [[feedback_track_questions_by_id]]
- [[feedback_triage_from_decisions_not_file_status]]
- [[feedback_pop_bugs_only_rows_archive]]

## Dispatching and watching agents {#agents}

- [[feedback_every_dispatch_states_its_limits]]
- [[feedback_runner_lane_limit_plus_one]]
- [[feedback_usage_budget_lead_context]]
- [[feedback_spec_writer_on_opus]]
- [[feedback_planning_runs_on_fable]]
- [[feedback_idle_notification_can_predate_your_message]]
- [[feedback_check_the_log_when_an_agent_idles_on_a_background_run]]
- [[feedback_commit_amendments_in_agent_clones]]
- [[feedback_keep_utilization_watch_armed]]
- [[feedback_watch_loop_baselines_existing_files]]
- [[feedback_watch_loops_need_a_deadline]]

## Clones and search scope {#clones}

- [[feedback_littlebig_permission_scope]]
- [[feedback_isolate_work_in_littlebig_clones]]
- [[feedback_shared_tree_no_branch_switch]]
- [[feedback_clone_cleanup_checks_live_agent_use]]
- [[feedback_review_clones_cannot_see_dev_tree_failures]]
- [[feedback_never_search_from_root]]
- [[feedback_private_tmp_claude_permission_scope]]
- [[feedback_fleet_discovery_known_list_no_tree_walk]]
- [[feedback_bdep_search_skip_frameworks]]

## Live stores and the deploy tree {#deploy}

- [[feedback_subagents_read_only_on_live_stores]]
- [[feedback_store_calls_via_daemon]]
- [[feedback_deploy_tree_is_the_runtime]]
- [[feedback_deploy_tree_copy_only_under_grant]]
- [[feedback_rmx_binary_is_deploy]]
- [[feedback_refmatrix_dev_deploy_split]]
- [[feedback_push_from_dev_not_deploy]]
- [[feedback_backgrounded_cd_stays_in_subshell]]
- [[feedback_no_raw_prompts_in_public_repo]]
- [[feedback_external_calls_policy]]

## Restarting daemons, hub and hooks {#services}

- [[feedback_restart_daemon_after_promote]]
- [[feedback_hub_restart_via_launchctl]]
- [[feedback_launchd_install_force_leaves_it_unloaded]]
- [[feedback_shutdown_fix_needs_a_second_restart]]
- [[feedback_mcp_server_reload_and_orphans]]
- [[feedback_hub_kickstart_orphan_pileup]]
- [[feedback_install_hooks_no_claude_reaps]]
- [[feedback_hook_exit_127_check_launcher_path]]
- [[feedback_daemon_call_retries_multiply_timeouts]]
- [[feedback_version_bust_ui_assets]]

## Tests and gates that can fail {#tests}

- [[feedback_red_test_must_fail_at_head]]
- [[feedback_never_explain_away_a_failing_guard]]
- [[feedback_clean_corpus_hides_a_dead_gate]]
- [[feedback_green_tests_are_not_a_working_command]]
- [[feedback_verify_set_includes_repo_guards]]
- [[feedback_family_list_misses_generated_checks]]
- [[feedback_mutation_commit_must_hold_the_fix]]
- [[feedback_commit_before_mutation_revert]]
- [[feedback_mutation_must_fail_not_hang]]
- [[feedback_clear_pycache_after_mutation]]
- [[feedback_check_power_before_diagnosing_slow_lanes]]
- [[feedback_replace_running_scripts_atomically]]

## Evidence before claims {#evidence}

- [[feedback_a_verification_is_an_identifier]]
- [[feedback_read_identifiers_at_write_time]]
- [[feedback_causal_story_before_evidence]]
- [[feedback_compare_failures_by_error_not_name]]
- [[feedback_read_the_gate_verdict_line]]
- [[feedback_measure_the_outcome_not_the_wall]]
- [[feedback_measure_the_path_users_run]]
- [[feedback_measure_slow_before_mechanism]]
- [[feedback_lsof_the_stuck_process]]
- [[feedback_verify_fix_reachable_from_master]]
- [[feedback_verify_memory_by_recall_not_get]]
- [[feedback_search_a_fragment_not_the_whole_message]]
- [[feedback_measurable_benefit_is_not_the_reason]]
- [[feedback_go_no_go_ranges_not_predrop]]
- [[feedback_measure_rmx_on_its_own_problem]]

## Loud failures, reuse, one path {#design}

- [[feedback_errors_fail_loudly_on_the_console]]
- [[feedback_stm_capture_is_a_memory_path]]
- [[feedback_no_silent_failures]]
- [[feedback_main_path_must_exercise_core_mechanisms]]
- [[feedback_reuse_shared_stoplist]]
- [[feedback_prefer_existing_infra]]
- [[feedback_converge_repeated_shapes]]
- [[feedback_check_the_sibling_condition]]
- [[feedback_decay_never_loses_knowledge]]
- [[feedback_dry_run_match_real_cost]]

## Session state and capture {#session}

- [[feedback_save_state_commit_adds_all]]
- [[feedback_save_state_includes_promote]]
- [[feedback_save_state_means_handoff]]
- [[feedback_recall_state_means_resume]]
- [[feedback_bind_capture_to_mandatory]]
- [[feedback_focus_note_no_backticks]]
- [[feedback_capture_reasoning_in_stm]]
- [[feedback_mcp_first_agent_stm]]
- [[feedback_task_reminder_gate_on_signal]]

## Injection and retrieval {#injection}

- [[feedback_rule_placement_by_injection_event]]
- [[feedback_hook_text_is_paid_in_tokens]]
- [[feedback_injection_presentation_rules]]
- [[feedback_low_use_means_improve_not_drop]]
- [[feedback_operational_content_same_partition_not_skewing]]
- [[feedback_operational_content_not_in_graph]]
- [[feedback_generated_data_off_watched_tree]]
- [[feedback_rmxgrep_plain_env_is_standing]]
- [[feedback_grep_is_observed_not_answered]]
- [[feedback_rmxgrep_no_plain_escape]]
- [[feedback_rmxgrep_plain_escape]]
- [[feedback_rmx_first_retrieval]]

rel: specified-by -> [[task-26.10-feedback-class-map#d1-map]]
rel: derives-from -> [[reference_impression_classes]]
