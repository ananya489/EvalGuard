import '@testing-library/jest-dom/vitest'
class RO { observe() {} unobserve() {} disconnect() {} }
;(globalThis as unknown as { ResizeObserver: typeof RO }).ResizeObserver = RO
// jsdom does not implement scrollIntoView (used by the following log viewer).
if (!Element.prototype.scrollIntoView) Element.prototype.scrollIntoView = () => {}
