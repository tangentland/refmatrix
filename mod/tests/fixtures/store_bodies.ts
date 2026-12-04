// RECORDED by tests/test_verb_host_http.py from a real host (task 24.5 R13); do not edit: a host
// change fails that test, which prints the fresh text to commit here.
export const STORE_BODIES = {
  "context_200": {
    "body": {
      "ok": true,
      "replayed": false,
      "result": {
        "anchor": null,
        "degree": 0,
        "estimated_tokens": 5,
        "group_notes": {},
        "groups": {},
        "helix_neighbor_notes": [],
        "helix_note": null,
        "ref": "x",
        "total_neighbors": 0,
        "truncated": false
      }
    },
    "status": 200
  },
  "identity_file_stopped": {
    "code_path": "<code_path>",
    "dev_reason": "<dev_reason>",
    "dev_tree": "<dev_tree>",
    "format": 1,
    "http_error": null,
    "http_socket": "<store_root>/rmxd-http.sock",
    "http_socket_bytes": "<bytes>",
    "identity_error": null,
    "pid": "<pid>",
    "project_root": "<project_root>",
    "python": "<python>",
    "rmx_bin": null,
    "rmx_bin_error": "cannot tell which rmx to render into a plist: this process was started as '-c' (sys.argv[0]), which is not an `rmx`/`refmatrix` executable, and RMX_BIN is not set. Run the command with the rmx binary the plist should run (e.g. ~/bin/rmx), or set RMX_BIN to its absolute path.",
    "rmx_bin_source": null,
    "socket": "<store_root>/rmxd.sock",
    "started_at": "<ts>",
    "started_epoch": "<epoch>",
    "stopped_at": "<ts>",
    "stopped_epoch": "<epoch>",
    "store_name": "proj",
    "store_root": "<store_root>",
    "verb_count": "<count>",
    "verb_hashes": "<verb_hashes>",
    "verb_schema_hash": "<hash>",
    "version": "<version>"
  },
  "job_done": {
    "body": {
      "ok": true,
      "replayed": false,
      "result": {
        "replayed": false,
        "result": {
          "gate": "rec245",
          "timeout": 600.0
        },
        "status": "done"
      }
    },
    "status": 200
  },
  "job_running": {
    "body": {
      "ok": true,
      "replayed": false,
      "result": {
        "status": "running"
      }
    },
    "status": 200
  },
  "store_identity_200": {
    "body": {
      "ok": true,
      "replayed": false,
      "result": {
        "code_path": "<code_path>",
        "consistent": true,
        "dev_reason": "<dev_reason>",
        "dev_tree": "<dev_tree>",
        "format": 1,
        "http_error": null,
        "http_socket": "<store_root>/rmxd-http.sock",
        "http_socket_bytes": "<bytes>",
        "identity_error": null,
        "live": {
          "busy": false,
          "heartbeat_age_s": "<age>",
          "pid": "<pid>",
          "up": true
        },
        "pid": "<pid>",
        "project_root": "<project_root>",
        "python": "<python>",
        "rmx_bin": null,
        "rmx_bin_error": "cannot tell which rmx to render into a plist: this process was started as '-c' (sys.argv[0]), which is not an `rmx`/`refmatrix` executable, and RMX_BIN is not set. Run the command with the rmx binary the plist should run (e.g. ~/bin/rmx), or set RMX_BIN to its absolute path.",
        "rmx_bin_source": null,
        "socket": "<store_root>/rmxd.sock",
        "started_at": "<ts>",
        "started_epoch": "<epoch>",
        "store_name": "proj",
        "store_root": "<store_root>",
        "verb_count": "<count>",
        "verb_hashes": "<verb_hashes>",
        "verb_schema_hash": "<hash>",
        "version": "<version>"
      }
    },
    "status": 200
  },
  "submit_202": {
    "body": {
      "job_id": "<job_id>",
      "ok": true
    },
    "status": 202
  },
  "verb_busy_503": {
    "body": {
      "error": {
        "message": "the daemon is busy",
        "type": "VerbBusyError"
      },
      "ok": false
    },
    "status": 503
  },
  "verb_error_422": {
    "body": {
      "error": {
        "message": "the verb failed",
        "type": "VerbError"
      },
      "ok": false
    },
    "status": 422
  },
  "verb_run_context_absent": {
    "exit": 4,
    "stdout": {
      "error": {
        "message": "daemon not running for <store_root>",
        "type": "VerbAbsentError"
      },
      "ok": false
    }
  }
}
