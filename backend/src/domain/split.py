def history_split(references, holdout_days, neighbors):
    dates = sorted({visit.service_day for visit in references})
    if len(dates) < holdout_days + 3:
        raise ValueError("除留出日外至少需要 3 个历史服务日")
    cutoff = dates[-holdout_days]
    training = [visit for visit in references if visit.service_day < cutoff]
    holdout = [visit for visit in references if visit.service_day >= cutoff]
    if len(training) < max(28, neighbors * 2) or len(holdout) < 12:
        raise ValueError("训练至少需要 28 条记录和每个近邻数对应的 2 条记录，留出至少需要 12 条")
    return training, holdout
