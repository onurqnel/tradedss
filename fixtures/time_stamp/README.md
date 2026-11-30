# Time stamp fixtures

What openssl wrote once, offline, for the time stamp tests: OpenSSL 4.1.0 23 Oct 2026. `make test`
runs no openssl. The authority is a throwaway one, `tsa.cnf`; its two private keys were deleted
after these commands, so nothing here can issue another token.

```sh
openssl req -x509 -newkey ec -pkeyopt ec_paramgen_curve:P-256 -nodes -keyout ca.key -out ca.crt -days 36500 -subj "/CN=swing-trade throwaway test CA"
openssl req -new -newkey ec -pkeyopt ec_paramgen_curve:P-256 -nodes -keyout tsa.key -out tsa.csr -subj "/CN=swing-trade throwaway test TSA"
openssl x509 -req -in tsa.csr -CA ca.crt -CAkey ca.key -CAcreateserial -days 36500 -extfile tsa.cnf -extensions tsa_ext -out tsa.crt
echo 01 > tsaserial
openssl ts -query -digest 0000000000000000000000000000000000000000000000000000000000000000 -sha256 -cert -no_nonce -out zero.tsq
openssl ts -query -digest 8d7888e15e9e61f5409adb31dced53ccddff3c5d51cb8493751f50898e3ac880 -sha256 -cert -no_nonce -out e1.tsq
openssl ts -reply -config tsa.cnf -queryfile e1.tsq -out e1.tsr
openssl ts -reply -in e1.tsr -token_out -out e1.tst
openssl ts -reply -config tsa.cnf -queryfile e1.tsq -token_out -out e1-again.tst
openssl ts -query -data e1.json -sha512 -cert -no_nonce -out sha512.tsq
openssl ts -reply -config tsa.cnf -queryfile sha512.tsq -out sha512.tsr
openssl ts -query -data e1.json -sha1 -cert -no_nonce -out sha1.tsq
openssl ts -reply -config tsa.cnf -queryfile sha1.tsq -out sha1.tsr
```

`e1.json` is the track record entry `E1` of `tests/reference/test_track_record.py`, whose
`sha256sum` is the digest of `e1.tsq`. `openssl ts -reply -in <file> -text` (with `-token_in`
for a `.tst`) reads:

| File | Status | Imprint | Time stamp |
|---|---|---|---|
| `e1.tsr` | Granted | sha256, `e1.json`'s | Nov 30 12:44:59.155 2026 GMT |
| `e1-again.tst` | (a token) | sha256, `e1.json`'s | Nov 30 12:44:59.161 2026 GMT |
| `sha512.tsr` | Granted | sha512 | Nov 30 12:44:59.167 2026 GMT |
| `sha1.tsr` | Rejected: "Message digest algorithm is not supported." | none | none |

Both tokens of `e1.json` pass the signature check, exit 0:

```sh
openssl ts -verify -data e1.json -in e1.tst -token_in -CAfile ca.crt -untrusted tsa.crt
```
