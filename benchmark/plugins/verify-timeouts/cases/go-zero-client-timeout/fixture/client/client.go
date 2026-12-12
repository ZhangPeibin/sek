package client

import "net/http"

var HTTP = &http.Client{}

func Get(url string) (*http.Response, error) {
	return HTTP.Get(url)
}
