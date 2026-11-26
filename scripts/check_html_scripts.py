import glob

html_files = glob.glob('frontend/**/*.html', recursive=True)
for f in html_files:
    with open(f, 'r', encoding='utf-8') as fp:
        content = fp.read()
    has_config = 'config.js' in content
    has_main = 'main.js' in content
    if has_main:
        config_idx = content.find('config.js')
        main_idx = content.find('main.js')
        order_ok = has_config and (config_idx < main_idx)
        print(f"{f}: config={has_config}, main={has_main}, order_ok={order_ok}")
    else:
        print(f"{f}: no main.js")
