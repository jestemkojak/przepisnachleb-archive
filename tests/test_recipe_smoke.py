def test_recipe_package_imports():
    import recipe_md

    assert recipe_md.__doc__


def test_markdownify_available():
    from markdownify import markdownify

    assert markdownify("<b>hi</b>").strip() == "**hi**"
