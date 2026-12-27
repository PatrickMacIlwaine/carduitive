module.exports = {
  root: true,
  env: { browser: true, es2020: true, node: true },
  extends: [
    'eslint:recommended',
    'plugin:@typescript-eslint/recommended',
    'plugin:react-hooks/recommended',
  ],
  ignorePatterns: ['dist', 'node_modules', '*.test.ts', '**/*.test.ts'],
  parser: '@typescript-eslint/parser',
  plugins: ['@typescript-eslint', 'react-hooks', 'react-refresh'],
  rules: {
    // Keep `any` an error: CLAUDE.md bans `any` in code. The four standing
    // exceptions (Lobby.game_state, WebSocketMessage payload, and the two
    // `as any` casts in useLobby) are suppressed individually at those sites
    // with a comment, not by weakening this rule.
    '@typescript-eslint/no-explicit-any': 'error',
    // HMR-only rule: files exporting non-components alongside components
    // (e.g. contexts, hooks) are intentional in this codebase. Turning it
    // off (rather than 'warn') keeps the lint script's --max-warnings 0
    // meaningful for real errors instead of failing on HMR guidance.
    'react-refresh/only-export-components': 'off',
  },
}
