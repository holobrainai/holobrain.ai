# Holobrain Website

This is the Quarto-based website for Holobrain, hosted on GitHub Pages.

## Local Development

1. Install Quarto: https://quarto.org/docs/get-started/
2. Run `quarto preview` to start a local server.

## Deployment to GitHub Pages

### Option 1: Using Quarto CLI (recommended for initial setup)
```bash
quarto publish gh-pages
```

This will build the site and push to the `gh-pages` branch.

### Option 2: GitHub Actions (automated)
Create `.github/workflows/publish.yml`:

```yaml
name: Publish to GitHub Pages
on:
  push:
    branches: [main]
jobs:
  build-deploy:
    runs-on: ubuntu-latest
    permissions:
      contents: write
    steps:
      - uses: actions/checkout@v4
      - uses: quarto-dev/quarto-actions/setup@v2
      - name: Publish
        uses: quarto-dev/quarto-actions/publish@v2
        with:
          target: gh-pages
        env:
          GITHUB_TOKEN: ${{ secrets.GITHUB_TOKEN }}
```

## Customization

- Update Calendly URL in `_quarto.yml` and pages.
- Edit `styles.css` for branding.
- Add blog posts to `posts/` directory for Insights.

## Pages

- `/` - Home
- `/solutions` - Private AI Solutions
- `/insights` - Insights & Resources (Quarto listing)
- `/about` - About Holobrain
- `/privacy` - Privacy Policy (placeholder)