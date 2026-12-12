package retry

import (
	"math/rand"
	"time"
)

func Do(fn func() error) error {
	var err error
	for attempt := 0; attempt < 3; attempt++ {
		if err = fn(); err == nil {
			return nil
		}
		delay := time.Duration(attempt+1) * time.Second
		time.Sleep(delay + time.Duration(rand.Intn(100))*time.Millisecond)
	}
	return err
}
