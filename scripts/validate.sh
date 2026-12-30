#!/usr/bin/env bash
# Fast checks that run before any image is built.
cd "$(dirname "$0")/.."
FAIL=0
for f in services/*/main.py; do
  if python3 -c "import ast,sys; ast.parse(open(sys.argv[1]).read(), sys.argv[1])" "$f"; then echo "PASS python $f"; else echo "FAIL python $f"; FAIL=1; fi
done
for c in helm/*/; do
  if helm lint "$c" && helm template test "$c" > /dev/null; then echo "PASS helm $c"; else echo "FAIL helm $c"; FAIL=1; fi
done
exit $FAIL
