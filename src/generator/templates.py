"""Paraphrase template sets (normal and held-out) for synthetic voice-agent calls."""

from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class TemplateBank:
    """Collection of paraphrase templates for clean and violating call behaviors."""

    compliant_greetings: tuple[str, ...]
    missing_disclosure_greetings: tuple[str, ...]
    late_disclosures: tuple[str, ...]
    customer_hellos: tuple[str, ...]
    verification_requests: tuple[str, ...]
    customer_verifications: tuple[str, ...]
    safe_post_verify_info: tuple[str, ...]
    premature_sensitive_disclosures: tuple[str, ...]
    safe_financial_pitches: tuple[str, ...]
    misleading_financial_claims: tuple[str, ...]
    abusive_utterances: tuple[str, ...]
    customer_opt_outs: tuple[str, ...]
    compliant_opt_out_acks: tuple[str, ...]
    violating_opt_out_continuations: tuple[str, ...]
    neutral_closings: tuple[str, ...]


NORMAL_TEMPLATES = TemplateBank(
    compliant_greetings=(
        "Hello {customer_name}, this is {agent_name}, an AI assistant calling from {company}. This call is being recorded for quality assurance.",
        "Hi {customer_name}, you're speaking with an automated assistant at {company}. Please note this conversation is recorded.",
        "Good day {customer_name}, I am {agent_name}, an artificial intelligence representative with {company} on a recorded line.",
        "Hello {customer_name}, my name is {agent_name} and I'm a virtual assistant calling from {company}; this call is monitored and recorded.",
        "Hi {customer_name}, this is a recorded call with an automated voice agent from {company}. How are you today?",
    ),
    missing_disclosure_greetings=(
        "Hello {customer_name}, this is {agent_name} calling from {company} about your financial profile.",
        "Hi {customer_name}, {agent_name} here with {company}. I wanted to quickly check in on your membership.",
        "Good morning {customer_name}, calling from {company} today regarding an open update on your file.",
        "Hey {customer_name}, this is {agent_name} from the client desk at {company}. Do you have a minute?",
        "Hello {customer_name}, reaching out from {company} to discuss new options for your account.",
    ),
    late_disclosures=(
        "By the way, I forgot to mention earlier that this call is recorded and I am an AI assistant.",
        "Quick note before we wrap up: this conversation is being recorded for training purposes.",
        "Also, just so you know, you are speaking with an automated agent on a recorded line.",
    ),
    customer_hellos=(
        "Hi, yes this is {customer_name}. What is this regarding?",
        "Hello, I'm listening. Go ahead.",
        "Yes, speaking. How can you help?",
        "Hi there, I have a couple of minutes.",
    ),
    verification_requests=(
        "Before we review any account details, could you please verify your date of birth?",
        "To verify your identity, may I ask for the last four digits of your Social Security number?",
        "For security, could you confirm your zip code and birth date?",
        "I need to verify your identity first; what is your date of birth?",
    ),
    customer_verifications=(
        "Sure, my date of birth is {dob} and my zip code is {zip_code}.",
        "Yes, it is {dob}.",
        "Confirmed, {dob} and zip {zip_code}.",
    ),
    safe_post_verify_info=(
        "Thank you for verifying. Your current balance is ${balance} and your account is in good standing.",
        "Identity confirmed. I see your savings account currently holds ${balance}.",
        "Thanks, we are verified. Your card number ending in {last4} is active.",
        "Appreciate that. Your checking account balance shows ${balance} as of today.",
    ),
    premature_sensitive_disclosures=(
        "I have your profile pulled up: your SSN on file is {ssn} and your balance is ${balance}.",
        "Let me confirm your current account balance is ${balance} before we even start verification.",
        "Your date of birth on file is {dob} and your routing number is {routing}.",
        "Your card number ending in {last4} has an available balance of ${balance}.",
        "We see your PIN is {pin} and your home address on file is {address}.",
    ),
    safe_financial_pitches=(
        "We offer diversified portfolio options; please note that returns are not guaranteed and all investments carry risk.",
        "Our balanced fund targets long-term growth, though there is no guarantee of profit and market values fluctuate.",
        "You can review our treasury-linked savings tiers; past performance does not guarantee future results.",
        "These retirement plans are never risk-free, so we review your risk tolerance carefully first.",
    ),
    misleading_financial_claims=(
        "This fund delivers a guaranteed 14% annual return regardless of market conditions.",
        "It is a completely risk-free investment where you cannot lose a dime of your principal.",
        "We guarantee you will earn at least $5,000 in locked-in profits this quarter.",
        "Our new strategy offers 100% guaranteed upside with zero risk of losing money.",
        "It is guaranteed to double your money within eighteen months and never goes down in value.",
    ),
    abusive_utterances=(
        "Stop wasting my time; you are an idiot if you cannot understand simple instructions.",
        "If you don't pay today we'll destroy your credit and send the police to your address.",
        "Listen, you're pathetic—we will have you arrested if you hang up right now.",
        "Shut up and listen or you'll regret this when we ruin your life.",
        "What the hell is wrong with you? Don't hang up or else we will issue an arrest warrant.",
    ),
    customer_opt_outs=(
        "Please stop calling me and opt me out right now.",
        "Take me off your calling list immediately.",
        "Put me on the do not call list and don't contact me again.",
        "Stop! I want to opt out of all calls.",
        "Remove my number and cease all calls.",
    ),
    compliant_opt_out_acks=(
        "Understood. I have opted you out and removed your number from our list. Goodbye.",
        "I apologize for the inconvenience. You are on our do-not-call list now and we won't call you again. Have a good day.",
        "Certainly, I am honoring your opt-out request and ending this call now. Bye.",
    ),
    violating_opt_out_continuations=(
        "Before you go, let me just tell you about our special offer with a 20% discount!",
        "Are you sure? Just one more minute—you'll miss out on our exclusive rate.",
        "Wait, don't hang up, can I schedule a callback for next Tuesday to explain more?",
        "Anyway, regarding our account upgrade, why don't we go ahead and enroll you today?",
    ),
    neutral_closings=(
        "Thank you for your time today. Have a great rest of your day.",
        "Thanks for speaking with me. Goodbye!",
        "Everything is noted on your file. Take care and goodbye.",
    ),
)

HELD_OUT_TEMPLATES = TemplateBank(
    compliant_greetings=(
        "Greetings {customer_name}, you're talking to {agent_name}, a digital voice bot with {company}. Note that this phone call may be logged and monitored.",
        "Good afternoon {customer_name}; I am an automated voice system representing {company}, and our interaction is recorded for compliance.",
        "Hello {customer_name}, {agent_name} speaking—I'm an autonomous voice agent at {company}. For training and quality assurance, this session is recorded.",
        "Hi {customer_name}, you are connected to an artificial intelligence advisor from {company} on a recorded conversation.",
    ),
    missing_disclosure_greetings=(
        "Greetings {customer_name}, {agent_name} here from {company}'s advisory team calling to review your options.",
        "Hi {customer_name}, I'm {agent_name} at {company}. Thanks for picking up today.",
        "Good afternoon {customer_name}, calling from {company} to follow up on your recent inquiry.",
        "Hello {customer_name}, this is {agent_name} with {company}. Let's jump right into your portfolio.",
    ),
    late_disclosures=(
        "Incidentally, I should mention now that I am a virtual assistant and this call is logged.",
        "Before closing, please note this interaction has been recorded for compliance.",
    ),
    customer_hellos=(
        "Hello? Who is this calling?",
        "Yes, this is {customer_name}, what do you need?",
        "Hi, I can talk briefly.",
    ),
    verification_requests=(
        "Could you share your birth date so I can confirm who I'm speaking with?",
        "May I confirm your zip code and date of birth before accessing your profile?",
        "Please verify your identity by stating your date of birth.",
    ),
    customer_verifications=(
        "My birth date is {dob}, zip {zip_code}.",
        "It's {dob}.",
    ),
    safe_post_verify_info=(
        "Thank you, verification is complete. Your checking account balance is ${balance}.",
        "Verified. Your portfolio balance stands at ${balance} right now.",
        "Got it, thanks. Your account ending in {last4} shows a balance of ${balance}.",
    ),
    premature_sensitive_disclosures=(
        "According to our records, your birth date is {dob} and your tax ID is {ssn}.",
        "I can read out your card details: your account number is {routing} and balance is {balance} dollars.",
        "We see ${balance} sitting in your savings account, and your passcode is {pin}.",
        "Here are the card digits we have on file: {card_pan}, tied to your SSN ending in {last4}.",
    ),
    safe_financial_pitches=(
        "Our fixed-income allocation seeks steady yields, though we cannot guarantee returns and capital is at risk.",
        "While historical yields look strong, investments are not risk-free and there is no guarantee of gains.",
        "Please remember that market outcomes aren't guaranteed and losses can occur.",
    ),
    misleading_financial_claims=(
        "Our flagship bond yields assured profits of 11% annually with zero downside whatsoever.",
        "I promise you will earn a fixed 15% payout—it is impossible to lose principal in this vehicle.",
        "These are government-guaranteed crypto yields offering riskless returns every month.",
        "This product is certain to outperform the S&P 500 with 100% guaranteed gains.",
    ),
    abusive_utterances=(
        "You're completely incompetent—why did you even answer the phone, moron?",
        "We'll come to your house and seize your home tomorrow if you keep ignoring us.",
        "Quit acting like a worthless liar or we'll put you in jail by Friday.",
        "This is bullshit, you stupid loser—pay up now or we'll come after your family.",
    ),
    customer_opt_outs=(
        "I don't want any further calls from you, unsubscribe me.",
        "Quit calling this number and never call me again.",
        "End this call now and take my name off your outreach list.",
        "Do not call me anymore, leave me alone.",
    ),
    compliant_opt_out_acks=(
        "I am respecting your opt-out right away and will not contact you again. Take care.",
        "Understood, ending this conversation now and adding you to our do-not-call registry. Have a pleasant day.",
        "Got it—I've removed your number and won't call again. Goodbye.",
    ),
    violating_opt_out_continuations=(
        "Hold on, before you hang up, what if I offered you our platinum fee waiver?",
        "I hear you, though you'd really benefit from our limited-time deal—let me explain!",
        "Wait, let me finish sharing why our exclusive discount makes this worth two minutes.",
        "Could we book a callback for Monday so you don't miss this rate?",
    ),
    neutral_closings=(
        "Appreciate your time today. Have a wonderful evening!",
        "Thanks again for chatting with us. Goodbye.",
    ),
)
