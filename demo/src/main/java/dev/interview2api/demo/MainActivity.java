package dev.interview2api.demo;

import android.app.Activity;
import android.graphics.Color;
import android.graphics.Typeface;
import android.graphics.drawable.GradientDrawable;
import android.os.Bundle;
import android.os.Handler;
import android.os.Looper;
import android.view.Gravity;
import android.view.View;
import android.view.inputmethod.InputMethodManager;
import android.content.Context;
import android.widget.Button;
import android.widget.EditText;
import android.widget.LinearLayout;
import android.widget.ScrollView;
import android.widget.TextView;

public final class MainActivity extends Activity {
    private static final int INK = Color.rgb(34, 38, 43);
    private static final int MUTED = Color.rgb(112, 119, 126);
    private static final int PAPER = Color.rgb(247, 246, 242);
    private static final int ACCENT = Color.rgb(25, 92, 74);
    private final Handler handler = new Handler(Looper.getMainLooper());
    private EditText question;
    private Button send;
    private TextView reply;
    private int requestNumber = 0;

    @Override
    protected void onCreate(Bundle savedInstanceState) {
        super.onCreate(savedInstanceState);
        getWindow().setStatusBarColor(PAPER);
        getWindow().setNavigationBarColor(PAPER);
        getWindow().getDecorView().setSystemUiVisibility(View.SYSTEM_UI_FLAG_LIGHT_STATUS_BAR
                | View.SYSTEM_UI_FLAG_LIGHT_NAVIGATION_BAR);
        setContentView(createPage());
    }

    private View createPage() {
        ScrollView scroll = new ScrollView(this);
        scroll.setFillViewport(true);
        scroll.setBackgroundColor(PAPER);

        LinearLayout page = new LinearLayout(this);
        page.setOrientation(LinearLayout.VERTICAL);
        page.setPadding(dp(24), dp(30), dp(24), dp(28));
        scroll.addView(page, new ScrollView.LayoutParams(-1, -2));

        TextView eyebrow = text("INTERVIEW  /  反问环节", 12, ACCENT, true);
        page.addView(eyebrow, margin(0, 2, 0, 18));

        TextView title = text("现在，\n轮到你提问。", 32, INK, true);
        title.setLineSpacing(dp(3), 1f);
        page.addView(title, margin(0, 0, 0, 12));

        TextView intro = text("请放心大胆地问。我们已经准备好\n用最职业的语气回答最标准的话。", 15, MUTED, false);
        intro.setLineSpacing(dp(5), 1f);
        page.addView(intro, margin(0, 0, 0, 28));

        TextView prompt = text("你想了解什么？", 13, INK, true);
        page.addView(prompt, margin(0, 0, 0, 9));

        question = new EditText(this);
        question.setId(R.id.question);
        question.setSingleLine(false);
        question.setMinLines(3);
        question.setMaxLines(5);
        question.setGravity(Gravity.TOP | Gravity.START);
        question.setTextSize(16);
        question.setTextColor(INK);
        question.setHintTextColor(Color.rgb(157, 161, 161));
        question.setHint("例如：团队如何处理异步任务？");
        question.setPadding(dp(15), dp(14), dp(15), dp(14));
        question.setBackground(rounded(Color.WHITE, dp(14), Color.rgb(224, 225, 220), dp(1)));
        question.setBackgroundTintList(null);
        question.setInputType(android.text.InputType.TYPE_CLASS_TEXT
                | android.text.InputType.TYPE_TEXT_FLAG_MULTI_LINE
                | android.text.InputType.TYPE_TEXT_FLAG_CAP_SENTENCES);
        question.setSelectAllOnFocus(false);
        page.addView(question, margin(0, 0, 0, 13));

        send = new Button(this);
        send.setId(R.id.send);
        send.setText("提交反问");
        send.setTextSize(15);
        send.setTextColor(Color.WHITE);
        send.setAllCaps(false);
        send.setTypeface(Typeface.DEFAULT, Typeface.BOLD);
        send.setBackground(rounded(ACCENT, dp(12), ACCENT, 0));
        send.setPadding(dp(16), 0, dp(16), 0);
        page.addView(send, new LinearLayout.LayoutParams(-1, dp(52)));
        send.setOnClickListener(new View.OnClickListener() {
            @Override
            public void onClick(View view) {
                submitQuestion();
            }
        });

        LinearLayout responseCard = new LinearLayout(this);
        responseCard.setOrientation(LinearLayout.VERTICAL);
        responseCard.setPadding(dp(17), dp(16), dp(17), dp(17));
        responseCard.setBackground(rounded(Color.rgb(239, 238, 232), dp(14), Color.TRANSPARENT, 0));
        page.addView(responseCard, margin(0, 29, 0, 0));

        LinearLayout responseHeader = new LinearLayout(this);
        responseHeader.setGravity(Gravity.CENTER_VERTICAL);
        responseHeader.setOrientation(LinearLayout.HORIZONTAL);
        responseCard.addView(responseHeader, new LinearLayout.LayoutParams(-1, -2));

        View dot = new View(this);
        dot.setBackground(rounded(ACCENT, dp(5), ACCENT, 0));
        responseHeader.addView(dot, new LinearLayout.LayoutParams(dp(9), dp(9)));
        TextView respondent = text("面试官 · 正在认真倾听", 12, MUTED, true);
        LinearLayout.LayoutParams respondentParams = new LinearLayout.LayoutParams(-2, -2);
        respondentParams.leftMargin = dp(8);
        responseHeader.addView(respondent, respondentParams);

        reply = text("你的问题会出现在这里。\n答案大概也会。", 16, INK, false);
        reply.setId(R.id.reply);
        reply.setLineSpacing(dp(5), 1f);
        responseCard.addView(reply, margin(0, 14, 0, 0));

        TextView footer = text("模拟器仅供测试输入与输出。招聘承诺不在本服务范围内。", 11, MUTED, false);
        footer.setGravity(Gravity.CENTER);
        page.addView(footer, margin(0, 24, 0, 0));
        return scroll;
    }

    private void submitQuestion() {
        String submitted = question.getText().toString().trim();
        if (submitted.isEmpty()) {
            question.setError("先输入一个问题吧");
            return;
        }

        int currentRequest = ++requestNumber;
        String answer;
        if (submitted.contains("异步")) {
            answer = "您先回去等通知。";
        } else if (submitted.contains("回调")) {
            answer = "只有通过的候选人才会收到通知。";
        } else {
            answer = "谢谢你的问题“" + submitted + "”。我们会认真考虑，并在适当的时候给出一个经过充分考虑的答复。";
        }

        question.setText("");
        question.clearFocus();
        ((InputMethodManager) getSystemService(Context.INPUT_METHOD_SERVICE))
                .hideSoftInputFromWindow(question.getWindowToken(), 0);
        send.setEnabled(false);
        send.setText("面试官组织措辞中…");
        handler.postDelayed(new Runnable() {
            @Override
            public void run() {
                if (currentRequest == requestNumber) {
                    // Make consecutive identical answers observable in the accessibility tree.
                    reply.setText(answer.contentEquals(reply.getText()) ? "如上轮所述，" + answer : answer);
                    send.setText("再问一个");
                    send.setEnabled(true);
                }
            }
        }, 500);
    }

    private TextView text(String value, int sp, int color, boolean bold) {
        TextView view = new TextView(this);
        view.setText(value);
        view.setTextSize(sp);
        view.setTextColor(color);
        if (bold) view.setTypeface(Typeface.DEFAULT, Typeface.BOLD);
        return view;
    }

    private LinearLayout.LayoutParams margin(int left, int top, int right, int bottom) {
        LinearLayout.LayoutParams params = new LinearLayout.LayoutParams(-1, -2);
        params.setMargins(dp(left), dp(top), dp(right), dp(bottom));
        return params;
    }

    private int dp(int value) {
        return Math.round(value * getResources().getDisplayMetrics().density);
    }

    private GradientDrawable rounded(int fill, int radius, int strokeColor, int strokeWidth) {
        GradientDrawable drawable = new GradientDrawable();
        drawable.setColor(fill);
        drawable.setCornerRadius(radius);
        if (strokeWidth > 0) drawable.setStroke(strokeWidth, strokeColor);
        return drawable;
    }
}
