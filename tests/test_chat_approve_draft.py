import json
import os
import shutil
import subprocess
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
CHAT_JS = ROOT / "web_ui" / "static" / "js" / "chat.js"


class TestChatApproveDraftAsFinal(unittest.TestCase):
    def test_chat_js_syntax_and_markup_wiring(self):
        src = CHAT_JS.read_text(encoding="utf-8")
        self.assertIn("function canApproveDraftAsFinal(", src)
        self.assertIn("function approveDraftAsFinal(", src)
        self.assertIn("function unapproveFinalDraft(", src)
        self.assertIn("onclick=\"approveDraftAsFinal(${idx})\"", src)
        self.assertIn("onclick=\"unapproveFinalDraft(${idx})\"", src)
        self.assertIn("✅ اعتماد كنسخة نهائية", src)
        self.assertIn("✅ النسخة النهائية المعتمدة", src)
        self.assertIn("↩️ إلغاء الاعتماد", src)

        node = shutil.which("node")
        if node:
            res = subprocess.run([node, "--check", str(CHAT_JS)], capture_output=True, text=True)
            self.assertEqual(res.returncode, 0, f"chat.js syntax error: {res.stderr}")

    def test_approve_and_unapprove_behavior_in_node(self):
        node = shutil.which("node")
        if not node:
            self.skipTest("node is not installed")

        harness = r"""
const fs = require('fs');
const vm = require('vm');
const src = fs.readFileSync(process.argv[1], 'utf8');

function extractFn(name) {
  const re = new RegExp('^function ' + name + '\\([^\\n]*\\{[\\s\\S]*?^\\}', 'm');
  const m = src.match(re);
  if (!m) throw new Error('missing ' + name);
  return m[0];
}

const fns = [
  'chatAnswerStages',
  'isFinalApprovedAnswer',
  'canApproveDraftAsFinal',
  'approveDraftAsFinal',
  'unapproveFinalDraft',
].map(extractFn).join('\n\n');

const ctx = {
  window: {},
  activeSessionId: 'chat_1',
  chatSessions: [{
    id: 'chat_1',
    title: 'مسألة بيع العينة',
    messages: [
      { role: 'user', content: 'ما حكم بيع العينة في المذاهب الأربعة؟' },
      { role: 'assistant', content: '# حكم بيع العينة\n\nاختلف الفقهاء في مسألة بيع العينة على قولين مشهورين...' },
      { role: 'user', content: 'اذكر مذهب الشافعي بتفصيل أكثر' },
      { role: 'assistant', content: 'ذهب الشافعي إلى صحة البيع ظاهرًا مع الكراهة في بعض الصور.' },
      { role: 'assistant', content: 'إعادة صياغة كاملة للبحث في حكم بيع العينة عند الأئمة الأربعة...', regenerated: true },
      { role: 'assistant', content: 'جواب استدراك علمي على مسألة العينة...', is_amendment_reply: true },
      { role: 'assistant', content: 'تعليق مختصر على لفظ العينة', selection_research: 'explain' },
      { role: 'assistant', content: '⚠️ تعذر الاتصال بالخادم' },
    ],
  }],
  saved: 0,
  persisted: 0,
  rendered: 0,
  sidebarRendered: 0,
  discState: 'open',
  toasts: [],
  isStoredOpening: () => false,
  discussionState: () => ctx.discState,
  setDiscussionState: (_id, st) => { ctx.discState = st; },
  saveChatSessions: () => { ctx.saved++; },
  persistChatSessionsNow: () => { ctx.persisted++; },
  renderSessionMessages: () => { ctx.rendered++; },
  renderChatHistorySidebar: () => { ctx.sidebarRendered++; },
  showToast: (m) => { ctx.toasts.push(m); },
};

vm.createContext(ctx);
vm.runInContext(fns, ctx);

const sess = ctx.chatSessions[0];
const stagesBefore = ctx.chatAnswerStages(sess);
const mapOf = (arr) => Object.fromEntries(arr.map(s => [s.idx, s]));
const before = mapOf(stagesBefore);

const out = {
  beforeKinds: {
    draft: before[1].kind,
    disc: before[3].kind,
    regen: before[4].kind,
    amend: before[5].kind,
    brief: before[6].kind,
  },
  beforeFinal1: ctx.isFinalApprovedAnswer(sess, 1),
  canApproveDraft1: ctx.canApproveDraftAsFinal(sess.messages[1], before[1].kind),
  canApproveShortDisc3: ctx.canApproveDraftAsFinal(sess.messages[3], before[3].kind),
  canApproveRegen4: ctx.canApproveDraftAsFinal(sess.messages[4], before[4].kind),
  canApproveAmend5: ctx.canApproveDraftAsFinal(sess.messages[5], before[5].kind),
  canApproveBrief6: ctx.canApproveDraftAsFinal(sess.messages[6], before[6].kind),
  canApproveErr7: ctx.canApproveDraftAsFinal(sess.messages[7], 'draft'),
};

// Approve the first draft
ctx.approveDraftAsFinal(1);
const afterApprove = mapOf(ctx.chatAnswerStages(sess));
out.afterApprove = {
  kind1: afterApprove[1].kind,
  label1: afterApprove[1].label,
  kind3: afterApprove[3].kind, // MUST remain 'discussion', NOT become 'draft'!
  final1: ctx.isFinalApprovedAnswer(sess, 1),
  canApprove1: ctx.canApproveDraftAsFinal(sess.messages[1], afterApprove[1].kind),
  approvedFlag: !!sess.messages[1].approved_as_final,
  discState: ctx.discState,
  saved: ctx.saved,
  persisted: ctx.persisted,
  rendered: ctx.rendered,
};

// Unapprove the first draft
ctx.unapproveFinalDraft(1);
const afterUndo = mapOf(ctx.chatAnswerStages(sess));
out.afterUndo = {
  kind1: afterUndo[1].kind,
  kind3: afterUndo[3].kind,
  final1: ctx.isFinalApprovedAnswer(sess, 1),
  canApprove1: ctx.canApproveDraftAsFinal(sess.messages[1], afterUndo[1].kind),
  approvedFlag: !!sess.messages[1].approved_as_final,
  stageField: sess.messages[1].stage || null,
};

// Approve regenerated draft and revert it
ctx.approveDraftAsFinal(4);
const afterRegenApprove = mapOf(ctx.chatAnswerStages(sess));
out.regenApproved = {
  kind4: afterRegenApprove[4].kind,
  label4: afterRegenApprove[4].label,
  final4: ctx.isFinalApprovedAnswer(sess, 4),
};
ctx.unapproveFinalDraft(4);
const afterRegenUndo = mapOf(ctx.chatAnswerStages(sess));
out.regenUndo = {
  kind4: afterRegenUndo[4].kind,
  final4: ctx.isFinalApprovedAnswer(sess, 4),
};

console.log(JSON.stringify(out));
"""
        res = subprocess.run([node, "-e", harness, str(CHAT_JS)], capture_output=True, text=True)
        self.assertEqual(res.returncode, 0, f"node harness failed: {res.stderr}")
        data = json.loads(res.stdout)

        self.assertEqual(data["beforeKinds"], {
            "draft": "draft",
            "disc": "discussion",
            "regen": "regenerated",
            "amend": "amendment",
            "brief": "brief",
        })
        self.assertFalse(data["beforeFinal1"])
        self.assertTrue(data["canApproveDraft1"])
        self.assertFalse(data["canApproveShortDisc3"])
        self.assertTrue(data["canApproveRegen4"])
        self.assertFalse(data["canApproveAmend5"])
        self.assertFalse(data["canApproveBrief6"])
        self.assertFalse(data["canApproveErr7"])

        self.assertEqual(data["afterApprove"]["kind1"], "final")
        self.assertEqual(data["afterApprove"]["label1"], "النسخة النهائية")
        self.assertEqual(data["afterApprove"]["kind3"], "discussion")
        self.assertTrue(data["afterApprove"]["final1"])
        self.assertFalse(data["afterApprove"]["canApprove1"])
        self.assertTrue(data["afterApprove"]["approvedFlag"])
        self.assertEqual(data["afterApprove"]["discState"], "closed")
        self.assertGreaterEqual(data["afterApprove"]["saved"], 1)
        self.assertGreaterEqual(data["afterApprove"]["persisted"], 1)
        self.assertGreaterEqual(data["afterApprove"]["rendered"], 1)

        self.assertEqual(data["afterUndo"]["kind1"], "draft")
        self.assertEqual(data["afterUndo"]["kind3"], "discussion")
        self.assertFalse(data["afterUndo"]["final1"])
        self.assertTrue(data["afterUndo"]["canApprove1"])
        self.assertFalse(data["afterUndo"]["approvedFlag"])
        self.assertIsNone(data["afterUndo"]["stageField"])

        self.assertEqual(data["regenApproved"]["kind4"], "final")
        self.assertEqual(data["regenApproved"]["label4"], "النسخة النهائية")
        self.assertTrue(data["regenApproved"]["final4"])

        self.assertEqual(data["regenUndo"]["kind4"], "regenerated")
        self.assertFalse(data["regenUndo"]["final4"])


if __name__ == "__main__":
    unittest.main()
