SHELL := /bin/bash
ROOT := $(dir $(abspath $(lastword $(MAKEFILE_LIST))))

.PHONY: test lint build-frontend
test:
	/bin/bash $(ROOT)scripts/test.sh
lint:
	/bin/bash $(ROOT)scripts/lint.sh
build-frontend:
	/bin/bash $(ROOT)scripts/build-frontend.sh
