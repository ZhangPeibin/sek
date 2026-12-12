package client

import (
	"context"
	"net/http"
	"time"
)

var HTTP = &http.Client{Timeout: 10 * time.Second}

func Get(ctx context.Context, url string) (*http.Response, error) {
	ctx, cancel := context.WithTimeout(ctx, 5*time.Second)
	defer cancel()
	req, err := http.NewRequestWithContext(ctx, http.MethodGet, url, nil)
	if err != nil {
		return nil, err
	}
	return HTTP.Do(req)
}
