import '@testing-library/jest-dom/vitest'
import { cleanup, configure } from '@testing-library/react'
import { afterEach } from 'vitest'

afterEach(cleanup)

// Tests continue as soon as the content appears. Busy computers may need longer than 1 second.
configure({ asyncUtilTimeout: 5000 })

// jsdom has no layout, so it cannot scroll. viteConfig.test.ts runs without a window.
if (typeof window !== 'undefined') window.scrollTo = () => {}
