from wayback_restore.paths import url_to_path

D = "przepisnachleb.pl"


def test_homepage():
    assert url_to_path("http://przepisnachleb.pl/", D) == "index.html"


def test_monthly_archive():
    assert url_to_path("http://przepisnachleb.pl/2013/02/", D) == "2013/02/index.html"


def test_pretty_permalink():
    assert url_to_path("http://przepisnachleb.pl/jak-upiec-chleb/", D) == \
        "jak-upiec-chleb/index.html"


def test_asset_keeps_real_path():
    url = "http://przepisnachleb.pl/wp-content/uploads/2013/02/bread.jpg"
    assert url_to_path(url, D) == "wp-content/uploads/2013/02/bread.jpg"


def test_path_without_extension_treated_as_directory():
    assert url_to_path("http://przepisnachleb.pl/o-mnie", D) == "o-mnie/index.html"


def test_query_string_becomes_filename_suffix():
    assert url_to_path("http://przepisnachleb.pl/?p=1031", D) == "index@p=1031.html"


def test_www_is_same_domain():
    assert url_to_path("http://www.przepisnachleb.pl/", D) == "index.html"


def test_external_host_goes_under_external():
    url = "https://secure.gravatar.com/avatar/abc.png"
    assert url_to_path(url, D) == "_external/secure.gravatar.com/avatar/abc.png"


def test_query_with_slash_is_sanitized():
    assert url_to_path("http://przepisnachleb.pl/?u=a/b", D) == "index@u=a_b.html"


def test_dotfile_segment_treated_as_directory():
    assert url_to_path("http://przepisnachleb.pl/.htaccess", D) == ".htaccess/index.html"


def test_double_slash_is_not_absolute():
    assert url_to_path("http://przepisnachleb.pl//etc/passwd", D) == "etc/passwd/index.html"


def test_dotdot_segments_are_stripped():
    assert url_to_path("http://przepisnachleb.pl/../../etc/passwd", D) == "etc/passwd/index.html"


def test_encoded_dotdot_segments_are_stripped():
    assert url_to_path("http://przepisnachleb.pl/%2e%2e/secret/x.jpg", D) == "secret/x.jpg"
