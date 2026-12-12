"""Deliberately fictional excerpts, based on the hackathon scenarios."""
def samples():
    rows = [
        ('Pricing for SaaS in India', 78, 'Webinar', False, [
            (0, 50, 'Welcome everyone. Can everyone hear me? We will start in a few minutes.'),
            (720, 810, 'Pricing should follow customer value. Interview customers about the workflow they would pay to improve.'),
            (1380, 1470, 'For SaaS onboarding, measure activation before changing pricing. Track whether new users reach their first useful outcome.'),
            (2400, 2490, 'Test a free trial against a guided demo. Compare activation and retention by customer segment, not just signups.'),
            (3180, 3270, 'Enroll now in our paid programme. Our agency has a limited offer for everyone watching.')]),
        ('Founders Unfiltered · Episode 112', 96, 'Podcast', False, [
            (1320, 1410, '[Speaker uncertain] Free trials help people discover value before they commit. Start the trial after the onboarding checklist.'),
            (1500, 1590, '[Speaker uncertain] I disagree with that approach. Free trials attract people who never activate. Use a guided onboarding call instead.'),
            (2700, 2790, 'Dekho, activation hi asli metric hai. Onboarding mein pehla useful outcome track karo, sirf signup nahi.')]),
        ('Pricing course · Module 4', 54, 'Course', False, [
            (120, 200, 'As we saw last time in Module 3, use the willingness-to-pay curve before selecting a pricing tier.'),
            (960, 1050, 'Compare pricing tiers by customer value and segment. This exercise assumes the segmentation work from the previous module.')]),
        ('Designing the first five minutes', 41, 'Talk', False, [
            (600, 690, 'As you can see on this slide, this diagram explains our onboarding flow. The difference is shown here.'),
            (1260, 1350, 'Ask the customer to finish one useful task in onboarding before adding secondary features.')]),
        ('Company all-hands · September', 88, 'Meeting', True, [
            (480, 570, 'This month we completed the planned operational updates.'),
            (3780, 3870, 'A quick note: the onboarding team will move into the customer activation group next month. The reorg changes the reporting line.')]),
        ('Behavioural economics · Guest lecture', 110, 'Lecture', False, []),
        ('Onboarding that sticks · Episode 37', 67, 'Podcast', False, [
            (840, 930, 'We saw activation go up 3x when we simplified onboarding. I do not have the study or source with me.'),
            (1860, 1950, 'Interview customers who dropped out of onboarding. Ask what they expected to accomplish and where they got stuck.'),
            (2400, 2490, 'For activation, measure a real customer outcome and compare cohorts. Do not mistake correlation for causation.')]),
    ]
    return [{'title': title, 'duration': minutes * 60, 'kind': kind, 'private': private, 'sample': True,
             'url': '', 'segments': [{'id': i, 'start': a, 'end': b, 'text': text} for i, (a,b,text) in enumerate(segments)]}
            for title, minutes, kind, private, segments in rows]
