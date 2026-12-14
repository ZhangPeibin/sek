package cache

import (
	"testing"
	"time"
)

func TestGetReturnsStoredValue(t *testing.T) {
	c := New(time.Minute)
	c.Set("USD/EUR", "0.92")
	got, ok := c.Get("USD/EUR")
	if !ok || got != "0.92" {
		t.Fatalf("got %q, ok=%v", got, ok)
	}
}

func TestGetExpires(t *testing.T) {
	c := New(-time.Second)
	c.Set("USD/EUR", "0.92")
	if _, ok := c.Get("USD/EUR"); ok {
		t.Fatal("expected expired entry")
	}
}
