# rates

A small service that serves exchange rates from an upstream provider.

```sh
go run ./cmd/server
curl 'http://localhost:8080/rate?base=USD&quote=EUR'
```
