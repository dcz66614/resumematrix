import { afterEach } from 'vitest'
import { cleanup } from '@testing-library/react'

// @testing-library/react auto-cleanup needs a global afterEach; this repo
// runs vitest with globals:false, so register cleanup explicitly.
afterEach(() => {
  cleanup()
})
