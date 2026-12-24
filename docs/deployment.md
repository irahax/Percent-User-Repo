# Website deployment

The website is a static GitHub Pages site. It reads a generated JSON index and has no database or application server.

## Local build

~~~sh
python3 tools/pur.py site-build
python3 -m http.server 8000 --directory site
~~~

The site-build command creates site/data/index.json from validated recipes and the maintainer approval registry. The generated file is ignored by Git.

## GitHub Pages

The Pages workflow runs on pushes to main and manual dispatch. It validates metadata, runs tests, generates site/data/index.json, uploads the site directory and deploys through GitHub Pages.

The repository's Pages hosting must be enabled and configured to use GitHub Actions in Settings → Pages before the first deployment. No custom domain is configured by this project. The default Pages URL should be confirmed in repository settings after enabling Pages.

Pull Request CI does not receive Pages deployment permissions.
