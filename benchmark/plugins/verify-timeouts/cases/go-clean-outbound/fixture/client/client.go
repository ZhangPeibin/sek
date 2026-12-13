package client

import (
	"context"
	"net/http"
	"time"
)

var HTTP = &http.Client{Timeout: 10 * time.Second}

func Get(ctx context.Context, url string) (*http.Response, error) {
	req, err := http.NewRequestWithContext(ctx, http.MethodGet, url, nil)
	if err != nil {
		return nil, err
	}
	return HTTP.Do(req)
}
