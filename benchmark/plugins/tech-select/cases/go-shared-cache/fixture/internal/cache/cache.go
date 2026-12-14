// Package cache is a small in-memory TTL cache shared by the services.
package cache

import (
	"sync"
	"time"
)

type entry struct {
	value  string
	expiry time.Time
}

type Cache struct {
	mu    sync.Mutex
	items map[string]entry
	ttl   time.Duration
}

func New(ttl time.Duration) *Cache {
	return &Cache{items: map[string]entry{}, ttl: ttl}
}

func (c *Cache) Get(key string) (string, bool) {
	c.mu.Lock()
	defer c.mu.Unlock()
	item, ok := c.items[key]
	if !ok || time.Now().After(item.expiry) {
		return "", false
	}
	return item.value, true
}

func (c *Cache) Set(key, value string) {
	c.mu.Lock()
	defer c.mu.Unlock()
	c.items[key] = entry{value: value, expiry: time.Now().Add(c.ttl)}
}
