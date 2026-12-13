package retry

import (
	"fmt"
	"math/rand"
	"time"
)

const maxAttempts = 3

func Do(fn func() error, retryable func(error) bool) error {
	var err error
	for attempt := 0; attempt < maxAttempts; attempt++ {
		if err = fn(); err == nil {
			return nil
		}
		if !retryable(err) {
			return err
		}
		if attempt == maxAttempts-1 {
			break
		}
		delay := time.Duration(1<<attempt) * time.Second
		time.Sleep(delay + time.Duration(rand.Intn(100))*time.Millisecond)
	}
	return fmt.Errorf("retry budget exhausted: %w", err)
}
