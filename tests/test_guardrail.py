import unittest

from flowpilot.guardrail import GuardrailPolicy, SafetyGuardrail
from flowpilot.models import ActionStep, ActionType, ConfirmationDecision, RiskLevel


class TestSafetyGuardrail(unittest.TestCase):
    def test_blocks_payment_by_default(self) -> None:
        guard = SafetyGuardrail(policy=GuardrailPolicy(enabled=True))
        step = ActionStep("s1", ActionType.CLICK, "立即支付")
        approved, req, decision = guard.evaluate(step, "立即支付 ¥299", "https://shop.local/pay")
        self.assertFalse(approved)
        self.assertIsNotNone(req)
        self.assertIsNotNone(decision)
        assert req is not None
        self.assertEqual(req.risk_level, RiskLevel.CRITICAL)
        self.assertIn("PAYMENT_CHECKOUT", req.matched_rules)

    def test_redacts_password_value_in_confirmation_hook(self) -> None:
        captured = []

        def hook(req):
            captured.append(req)
            return ConfirmationDecision(approved=True, reviewer="human_ops", note="verified")

        guard = SafetyGuardrail(confirmation_hook=hook)
        step = ActionStep("s2", ActionType.TYPE, "输入登录密码", value="super-secret-123")
        approved, req, _ = guard.evaluate(step, "登录密码", "https://auth.local/login")
        self.assertTrue(approved)
        self.assertEqual(len(captured), 1)
        self.assertEqual(captured[0].value_preview, "***REDACTED***")
        assert req is not None
        self.assertIn("AUTH_LOGIN_CREDENTIAL", req.matched_rules)

    def test_allows_low_risk_navigation_click(self) -> None:
        guard = SafetyGuardrail()
        step = ActionStep("s3", ActionType.CLICK, "查看商品详情")
        approved, req, decision = guard.evaluate(step, "查看商品详情", "https://shop.local/item/1")
        self.assertTrue(approved)
        self.assertIsNone(req)
        self.assertIsNone(decision)


if __name__ == "__main__":
    unittest.main()
