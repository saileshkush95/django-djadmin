"""Smoke tests: every djadmin screen must render for a staff user.

Run with:  uv run demo/manage.py test shop
"""

import html
import re
from datetime import datetime
from decimal import Decimal

from django.contrib.auth import get_user_model
from django.test import TestCase, override_settings
from django.urls import reverse
from django.utils import timezone

from shop.models import Category, Customer, Order, OrderItem, Product, Review, Tag

MODELS = ["category", "tag", "product", "customer", "order", "review"]


class AdminSmokeTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        User = get_user_model()
        cls.user = User.objects.create_superuser("root", "root@example.com", "pw-for-tests")

        cls.category = Category.objects.create(name="Coffee", slug="coffee")
        cls.tag = Tag.objects.create(name="organic", slug="organic")
        cls.product = Product.objects.create(
            name="Ethiopia Yirgacheffe",
            slug="ethiopia-yirgacheffe",
            sku="NW-1000",
            category=cls.category,
            status=Product.Status.ACTIVE,
            price=Decimal("24.00"),
            cost=Decimal("11.50"),
            stock=8,
        )
        cls.product.tags.add(cls.tag)
        cls.customer = Customer.objects.create(
            first_name="Ada", last_name="Okafor", email="ada@example.com", city="Lisbon", country="Portugal"
        )
        cls.order = Order.objects.create(
            reference="NW-2026-0001", customer=cls.customer, status=Order.Status.PAID
        )
        OrderItem.objects.create(order=cls.order, product=cls.product, quantity=2, unit_price=Decimal("24.00"))
        cls.review = Review.objects.create(
            product=cls.product, customer=cls.customer, rating=5, title="Great", is_published=True
        )

    def setUp(self):
        self.client.force_login(self.user)

    # -- the shell ------------------------------------------------------

    def test_dashboard_renders_with_stats_and_shell(self):
        response = self.client.get(reverse("admin:index"))
        self.assertEqual(response.status_code, 200)
        html = response.content.decode()
        self.assertIn('class="dj-shell"', html)
        self.assertIn("dj-sidebar", html)
        self.assertIn("djadmin/css/djadmin.css", html)
        self.assertIn("dj-stat", html)  # dashboard statistics rendered
        self.assertIn("dji-", html)  # icon sprite in use
        self.assertNotIn("admin/css/base.css", html)  # Django's stylesheet is gone

    def test_dashboard_stats_count_objects(self):
        response = self.client.get(reverse("admin:index"))
        labels = [stat["label"] for stat in response.context["djadmin_stats"]]
        counts = {stat["label"]: stat["count"] for stat in response.context["djadmin_stats"]}
        self.assertIn("Products", labels)
        self.assertEqual(counts["Products"], 1)
        self.assertEqual(counts["Orders"], 1)

    def test_delete_confirmations_get_a_dialog_host(self):
        # The dialog is progressive enhancement: the host is on the page, and
        # the delete link still points at the full confirmation page.
        response = self.client.get(reverse("admin:shop_review_change", args=[self.review.pk]))
        self.assertContains(response, 'id="dj-confirm-modal"')
        self.assertContains(response, reverse("admin:shop_review_delete", args=[self.review.pk]))

    def test_app_index(self):
        response = self.client.get(reverse("admin:app_list", args=["shop"]))
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "dj-app-card")

    def test_login_page_is_the_djadmin_one(self):
        self.client.logout()
        response = self.client.get(reverse("admin:login"))
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "dj-auth-card")

    # -- changelists ----------------------------------------------------

    def test_every_changelist_renders(self):
        for model in MODELS:
            with self.subTest(model=model):
                response = self.client.get(reverse(f"admin:shop_{model}_changelist"))
                self.assertEqual(response.status_code, 200)
                self.assertContains(response, "dj-changelist")

    def test_changelist_search_filters_and_pagination(self):
        url = reverse("admin:shop_product_changelist")
        response = self.client.get(url, {"q": "Ethiopia"})
        self.assertContains(response, "Ethiopia Yirgacheffe")
        response = self.client.get(url, {"q": "nothing-matches-this"})
        self.assertContains(response, "No products found")
        response = self.client.get(url, {"status__exact": "active"})
        self.assertContains(response, "dj-chip")  # active-filter chip
        self.assertContains(response, "Ethiopia Yirgacheffe")
        self.assertContains(response, "Clear all")

    def test_custom_filter_applies(self):
        url = reverse("admin:shop_product_changelist")
        self.assertContains(self.client.get(url, {"stock_level": "low"}), "Ethiopia Yirgacheffe")
        response = self.client.get(url, {"stock_level": "out"})
        self.assertNotContains(response, "Ethiopia Yirgacheffe")

    def test_bulk_action_runs(self):
        response = self.client.post(
            reverse("admin:shop_product_changelist"),
            {"action": "mark_archived", "_selected_action": [self.product.pk], "index": "0"},
            follow=True,
        )
        self.assertEqual(response.status_code, 200)
        self.product.refresh_from_db()
        self.assertEqual(self.product.status, Product.Status.ARCHIVED)
        self.assertContains(response, "dj-toast")  # messages render as toasts

    # -- forms ----------------------------------------------------------

    def test_every_add_form_renders(self):
        for model in MODELS:
            with self.subTest(model=model):
                response = self.client.get(reverse(f"admin:shop_{model}_add"))
                self.assertEqual(response.status_code, 200)
                self.assertContains(response, "dj-fieldset")
                self.assertContains(response, "dj-submit-row")

    def test_change_form_with_inlines_and_collapsed_fieldsets(self):
        response = self.client.get(reverse("admin:shop_order_change", args=[self.order.pk]))
        self.assertEqual(response.status_code, 200)
        html = response.content.decode()
        self.assertIn("dj-inline", html)
        self.assertIn("js-inline-admin-formset", html)  # Django's inlines.js hook survives
        self.assertIn("inline-related", html)
        self.assertIn("dj-fieldset-details", html)  # collapsible fieldset

    def test_change_form_saves(self):
        url = reverse("admin:shop_category_change", args=[self.category.pk])
        response = self.client.post(
            url, {"name": "Coffee beans", "slug": "coffee", "description": "", "is_active": "on",
                  "created_at_0": "2026-01-01", "created_at_1": "10:00:00"}, follow=True
        )
        self.assertEqual(response.status_code, 200)
        self.category.refresh_from_db()
        self.assertEqual(self.category.name, "Coffee beans")

    def test_history_page(self):
        response = self.client.get(reverse("admin:shop_product_history", args=[self.product.pk]))
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "change-history")

    def test_delete_confirmation(self):
        response = self.client.get(reverse("admin:shop_review_delete", args=[self.review.pk]))
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "dj-confirm-card")
        self.assertContains(response, "dj-summary")

    def test_delete_of_protected_object_explains_itself(self):
        # OrderItem protects Product, so this must render the "protected" branch.
        response = self.client.get(reverse("admin:shop_product_delete", args=[self.product.pk]))
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "dj-alert--warning")
        self.assertNotContains(response, "dj-confirm-card")

    def test_autocomplete_endpoint_still_works(self):
        response = self.client.get(
            reverse("admin:autocomplete"),
            {"app_label": "shop", "model_name": "order", "field_name": "customer", "term": "Ada"},
        )
        self.assertEqual(response.status_code, 200)
        self.assertIn("Ada Okafor", response.json()["results"][0]["text"])

    def test_popup_renders_without_chrome(self):
        response = self.client.get(reverse("admin:shop_category_add"), {"_popup": "1"})
        self.assertEqual(response.status_code, 200)
        html = response.content.decode()
        self.assertIn("dj-popup-shell", html)
        self.assertNotIn('class="dj-sidebar"', html)


class CommandPaletteTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        User = get_user_model()
        cls.user = User.objects.create_superuser("root", "root@example.com", "pw-for-tests")
        cls.staff = User.objects.create_user("clerk", "clerk@example.com", "pw-for-tests", is_staff=True)
        category = Category.objects.create(name="Coffee", slug="coffee")
        Product.objects.create(
            name="Kenya Nyeri AA", slug="kenya-nyeri-aa", sku="NW-1006",
            category=category, price=Decimal("27.50"), stock=4,
        )

    def test_palette_searches_models_and_objects(self):
        self.client.force_login(self.user)
        data = self.client.get(reverse("admin:djadmin_search"), {"q": "kenya"}).json()
        self.assertEqual(data["query"], "kenya")
        self.assertTrue(any(obj["label"] == "Kenya Nyeri AA" for obj in data["objects"]))

    def test_palette_lists_models_when_query_is_empty(self):
        self.client.force_login(self.user)
        data = self.client.get(reverse("admin:djadmin_search")).json()
        self.assertTrue(any(entry["label"] == "Products" for entry in data["models"]))
        self.assertEqual(data["objects"], [])

    def test_palette_respects_permissions(self):
        self.client.force_login(self.staff)  # staff, but no model permissions
        data = self.client.get(reverse("admin:djadmin_search"), {"q": "kenya"}).json()
        self.assertEqual(data["models"], [])
        self.assertEqual(data["objects"], [])

    def test_palette_requires_login(self):
        response = self.client.get(reverse("admin:djadmin_search"))
        self.assertEqual(response.status_code, 302)


class TrendTests(TestCase):
    def test_dashboard_trend_uses_a_date_field(self):
        User = get_user_model()
        user = User.objects.create_superuser("root", "root@example.com", "pw-for-tests")
        category = Category.objects.create(name="Tea", slug="tea")
        now = timezone.now()
        for index in range(3):  # this week
            Product.objects.create(
                name=f"Recent {index}", slug=f"recent-{index}", sku=f"R-{index}",
                category=category, price=Decimal("10"), created_at=now,
            )
        Product.objects.create(  # the week before
            name="Older", slug="older", sku="O-1", category=category,
            price=Decimal("10"), created_at=now - timezone.timedelta(days=10),
        )
        self.client.force_login(user)
        stats = {s["label"]: s for s in self.client.get(reverse("admin:index")).context["djadmin_stats"]}
        trend = stats["Products"]["trend"]
        self.assertEqual(trend["recent"], 3)
        self.assertEqual(trend["percent"], 200)  # 3 vs 1
        self.assertTrue(trend["up"])


class DatePickerTests(TestCase):
    """Django's calendar popups are replaced, not decorated."""

    @classmethod
    def setUpTestData(cls):
        User = get_user_model()
        cls.user = User.objects.create_superuser("dp", "dp@example.com", "pw-for-tests")
        cls.category = Category.objects.create(name="Tea", slug="tea")

    def setUp(self):
        self.client.force_login(self.user)

    def test_djangos_calendar_scripts_are_gone(self):
        response = self.client.get(reverse("admin:shop_category_change", args=[self.category.pk]))
        body = response.content.decode()
        self.assertNotIn("admin/js/calendar.js", body)
        self.assertNotIn("DateTimeShortcuts.js", body)
        self.assertIn("djadmin/js/datepicker.js", body)

    def test_datetime_renders_as_one_row(self):
        response = self.client.get(reverse("admin:shop_category_change", args=[self.category.pk]))
        body = response.content.decode()
        # One wrapper for both halves, and no <br> stacking Date: over Time:.
        self.assertIn('data-dj-picker="datetime"', body)
        self.assertIn("dj-picker--date", body)
        self.assertIn("dj-picker--time", body)
        self.assertNotIn('<p class="datetime">', body)

    def test_the_two_inputs_still_post_normally(self):
        """The markup changed; the field names Django reads did not."""
        url = reverse("admin:shop_category_change", args=[self.category.pk])
        response = self.client.post(
            url,
            {"name": "Tea", "slug": "tea", "description": "", "is_active": "on",
             "created_at_0": "2026-03-04", "created_at_1": "09:30:00"},
            follow=True,
        )
        self.assertEqual(response.status_code, 200)
        self.category.refresh_from_db()
        self.assertEqual(self.category.created_at.date().isoformat(), "2026-03-04")


class DateRangeFilterTests(TestCase):
    """The date filter is shortcut chips plus a real from/to range."""

    @classmethod
    def setUpTestData(cls):
        User = get_user_model()
        cls.user = User.objects.create_superuser("dr", "dr@example.com", "pw-for-tests")
        cls.customer = Customer.objects.create(
            first_name="Ada", last_name="Okafor", email="ada@example.com"
        )
        for day, reference in ((1, "A"), (10, "B"), (20, "C")):
            Order.objects.create(
                reference=reference,
                customer=cls.customer,
                created_at=timezone.make_aware(datetime(2026, 6, day, 12, 0)),
            )
        cls.url = reverse("admin:shop_order_changelist")

    def setUp(self):
        self.client.force_login(self.user)

    def test_chips_replace_djangos_five_links(self):
        body = self.client.get(self.url).content.decode()
        self.assertIn("dj-daterange", body)
        self.assertIn("Last 7 days", body)
        self.assertIn("Last month", body)
        # Django's own wording for the same filter.
        self.assertNotIn("Past 7 days", body)

    def test_a_shortcut_link_filters_without_javascript(self):
        """Each chip is a plain <a href> carrying the two filter parameters."""
        body = self.client.get(self.url).content.decode()
        hrefs = re.findall(r'<a href="([^"]*)" class="dj-chip', body)
        ranges = [href for href in hrefs if "created_at__gte" in href]
        self.assertTrue(ranges, "no shortcut carried a range")

        applied = self.client.get(self.url + html.unescape(ranges[0]))
        self.assertEqual(applied.status_code, 200)
        self.assertNotIn("e=1", applied.request["QUERY_STRING"])

    def test_a_range_selects_the_right_rows(self):
        applied = self.client.get(
            self.url, {"created_at__gte": "2026-06-05", "created_at__lt": "2026-06-15"}
        )
        self.assertEqual([o.reference for o in applied.context["cl"].result_list], ["B"])

    def test_the_visible_upper_bound_is_inclusive(self):
        """__lt is exclusive, so the field shows the day before it."""
        response = self.client.get(
            self.url, {"created_at__gte": "2026-06-01", "created_at__lt": "2026-06-21"}
        )
        body = response.content.decode()
        self.assertIn('data-dj-range="to" value="2026-06-20"', body)
        self.assertIn('data-dj-range-param="lt" value="2026-06-21"', body)

    def test_other_filters_survive_a_range(self):
        response = self.client.get(
            self.url, {"status__exact": "pending", "created_at__gte": "2026-06-05", "created_at__lt": "2026-06-15"}
        )
        self.assertEqual(response.status_code, 200)
        body = response.content.decode()
        # The chips rebuild the URL, so they must carry the status through.
        self.assertIn("status__exact=pending", body)


class HistoryPanelTests(TestCase):
    """History lives on the change page, not behind a button to another one."""

    @classmethod
    def setUpTestData(cls):
        User = get_user_model()
        cls.user = User.objects.create_superuser("hp", "hp@example.com", "pw-for-tests")
        cls.category = Category.objects.create(name="Cocoa", slug="cocoa")
        cls.url = reverse("admin:shop_category_change", args=[cls.category.pk])

    def setUp(self):
        self.client.force_login(self.user)

    def test_the_rail_replaces_the_history_button(self):
        body = self.client.get(self.url).content.decode()
        self.assertIn("dj-history-rail", body)
        self.assertNotIn("historylink", body)

    def test_a_saved_change_shows_up_in_the_rail(self):
        self.client.post(
            self.url,
            {"name": "Cocoa beans", "slug": "cocoa", "description": "", "is_active": "on",
             "created_at_0": "2026-01-01", "created_at_1": "10:00:00"},
            follow=True,
        )
        body = self.client.get(self.url).content.decode()
        self.assertIn("dj-history-item", body)
        self.assertIn("Changed Name", body)

    def test_the_separate_history_page_still_works(self):
        response = self.client.get(reverse("admin:shop_category_history", args=[self.category.pk]))
        self.assertEqual(response.status_code, 200)

    def test_an_add_form_has_no_rail(self):
        body = self.client.get(reverse("admin:shop_category_add")).content.decode()
        self.assertNotIn("dj-history-rail", body)


class NullableDateFilterTests(TestCase):
    """A nullable date field keeps Django's No date / Has date choices."""

    @classmethod
    def setUpTestData(cls):
        User = get_user_model()
        cls.user = User.objects.create_superuser("nd", "nd@example.com", "pw-for-tests")
        cls.customer = Customer.objects.create(
            first_name="Ada", last_name="Okafor", email="ada@example.com"
        )
        Order.objects.create(reference="A", customer=cls.customer)
        Order.objects.create(
            reference="B",
            customer=cls.customer,
            shipped_at=timezone.make_aware(datetime(2026, 6, 10, 12, 0)),
        )

    def setUp(self):
        self.client.force_login(self.user)

    def test_no_date_and_has_date_survive_as_chips(self):
        body = self.client.get(reverse("admin:shop_order_changelist")).content.decode()
        self.assertIn("No date", body)
        self.assertIn("Has date", body)

    def test_has_date_filters(self):
        response = self.client.get(
            reverse("admin:shop_order_changelist"), {"shipped_at__isnull": "False"}
        )
        self.assertEqual([o.reference for o in response.context["cl"].result_list], ["B"])


class AssetVersioningTests(TestCase):
    """djadmin's own CSS and JS must not survive an upgrade in a cache."""

    @classmethod
    def setUpTestData(cls):
        User = get_user_model()
        cls.user = User.objects.create_superuser("av", "av@example.com", "pw-for-tests")

    def test_every_djadmin_asset_is_stamped(self):
        self.client.force_login(self.user)
        body = self.client.get(reverse("admin:index")).content.decode()
        for asset in ("djadmin/css/djadmin.css", "djadmin/js/theme.js",
                      "djadmin/js/djadmin.js", "djadmin/js/datepicker.js"):
            self.assertRegex(body, re.escape(asset) + r"\?v=\w+")


class ToastPositionTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        User = get_user_model()
        cls.user = User.objects.create_superuser("tp", "tp@example.com", "pw-for-tests")

    def setUp(self):
        self.client.force_login(self.user)

    def test_default_is_the_top_right(self):
        body = self.client.get(reverse("admin:index")).content.decode()
        self.assertIn("dj-toasts--top-right", body)

    @override_settings(DJADMIN={"TOAST_POSITION": "bottom-left"})
    def test_the_position_is_configurable(self):
        body = self.client.get(reverse("admin:index")).content.decode()
        self.assertIn("dj-toasts--bottom-left", body)
