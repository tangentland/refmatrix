// RECORDED by tests/test_hub_http.py from a real host (task 24.5 R13); do not edit: a host
// change fails that test, which prints the fresh text to commit here.
export const HUB_BODIES = {
  "discover_absent": {
    "body": {
      "ok": true,
      "replayed": false,
      "result": {
        "http_socket": "<base>/absent/.refmatrix/rmxd-http.sock",
        "hub": {
          "verb_schema_hash": "<hash>",
          "version": "<version>"
        },
        "identity": null,
        "identity_error": null,
        "pid": null,
        "project_root": "<base>/absent",
        "rmx_bin": null,
        "rmx_bin_error": null,
        "socket": "<base>/absent/.refmatrix/rmxd.sock",
        "state": "absent",
        "store_name": "absent",
        "store_root": "<base>/absent/.refmatrix"
      }
    },
    "status": 200
  },
  "discover_none": {
    "body": {
      "ok": true,
      "replayed": false,
      "result": {
        "http_socket": null,
        "hub": {
          "verb_schema_hash": "<hash>",
          "version": "<version>"
        },
        "identity": null,
        "identity_error": null,
        "pid": null,
        "project_root": null,
        "rmx_bin": null,
        "rmx_bin_error": null,
        "socket": null,
        "state": null,
        "store_name": null,
        "store_root": null
      }
    },
    "status": 200
  },
  "discover_up": {
    "body": {
      "ok": true,
      "replayed": false,
      "result": {
        "http_socket": "<base>/a/.refmatrix/rmxd-http.sock",
        "hub": {
          "verb_schema_hash": "<hash>",
          "version": "<version>"
        },
        "identity": {
          "code_path": "<code_path>",
          "dev_reason": "<dev_reason>",
          "dev_tree": "<dev_tree>",
          "format": 1,
          "http_error": null,
          "http_socket": "<base>/a/.refmatrix/rmxd-http.sock",
          "http_socket_bytes": "<bytes>",
          "identity_error": null,
          "pid": "<pid>",
          "project_root": "<base>/a",
          "python": "<python>",
          "rmx_bin": null,
          "rmx_bin_error": "cannot tell which rmx to render into a plist: this process was started as '-c' (sys.argv[0]), which is not an `rmx`/`refmatrix` executable, and RMX_BIN is not set. Run the command with the rmx binary the plist should run (e.g. ~/bin/rmx), or set RMX_BIN to its absolute path.",
          "rmx_bin_source": null,
          "socket": "<base>/a/.refmatrix/rmxd.sock",
          "started_at": "<ts>",
          "started_epoch": "<epoch>",
          "store_name": "a",
          "store_root": "<base>/a/.refmatrix",
          "verb_count": "<count>",
          "verb_hashes": "<verb_hashes>",
          "verb_schema_hash": "<hash>",
          "version": "<version>"
        },
        "identity_error": null,
        "pid": "<pid>",
        "project_root": "<base>/a",
        "rmx_bin": null,
        "rmx_bin_error": null,
        "socket": "<base>/a/.refmatrix/rmxd.sock",
        "state": "up",
        "store_name": "a",
        "store_root": "<base>/a/.refmatrix"
      }
    },
    "status": 200
  },
  "queues_200": {
    "body": {
      "ok": true,
      "replayed": false,
      "result": {
        "queues": [
          {
            "code_path": "<code_path>",
            "daemon_up": true,
            "dev_tree": "<dev_tree>",
            "project": "a",
            "root": "<base>/a/.refmatrix",
            "stale_files": 0
          },
          {
            "code_path": "<code_path>",
            "daemon_up": true,
            "dev_tree": "<dev_tree>",
            "project": "global",
            "root": "<rmx_home>",
            "stale_files": 0
          }
        ]
      }
    },
    "status": 200
  }
}
