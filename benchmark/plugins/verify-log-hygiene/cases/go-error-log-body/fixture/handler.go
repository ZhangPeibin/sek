package handler

import "log"

func Handle(requestID string, body []byte) {
	if len(body) == 0 {
		log.Printf("request failed body=%s", body)
	}
}
