package main

import (
	"net/http"

	"example.com/rates/internal/rates"
)

func main() {
	client := rates.NewClient("https://rates.example.com")
	http.HandleFunc("/rate", func(w http.ResponseWriter, r *http.Request) {
		value, err := client.Lookup(
			r.URL.Query().Get("base"),
			r.URL.Query().Get("quote"),
		)
		if err != nil {
			http.Error(w, err.Error(), http.StatusBadGateway)
			return
		}
		w.Write([]byte(value))
	})
	http.ListenAndServe(":8080", nil)
}
