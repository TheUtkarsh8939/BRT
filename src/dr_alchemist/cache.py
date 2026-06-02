import json
from . import db


class Cache:
    def __init__(self):
        self.tickets = {}
        self.feedback = {}
        self.metas = {}
        self.ignorable = []

    def ticket_data_saver(self, ticket_data):
        self.tickets[ticket_data["id"]] = {
            "id": ticket_data["id"],
            "userId": ticket_data["user_id"],
            "userName": ticket_data["user_name"],
            "question": ticket_data.get("question"),
            "userThreadTs": ticket_data["user_thread_ts"],
            "staffThreadTs": ticket_data["staff_thread_ts"],
            "userChannelId": ticket_data["user_channel_id"],
            "staffChannelId": ticket_data["staff_channel_id"],
            "status": ticket_data["status"],
            "closedBy": ticket_data.get("closed_by"),
        }

    def get_ticket_by_id(self, ticket_id):
        if ticket_id not in self.tickets:
            ticket_data = db.get_ticket(ticket_id)
            if not ticket_data:
                return None
            self.ticket_data_saver(ticket_data)
        return self.tickets[ticket_id]

    def find_ticket_by_ts(self, ts):
        for ticket_id in self.tickets:
            if self.tickets[ticket_id]["staffThreadTs"] == ts:
                return self.tickets[ticket_id]
            if self.tickets[ticket_id]["userThreadTs"] == ts:
                return self.tickets[ticket_id]

        ticket_data = db.find_ticket(ts)
        if ticket_data:
            self.ticket_data_saver(ticket_data)
            return self.tickets[ticket_data["id"]]
        return None

    def open_ticket(self, ticket_id):
        if ticket_id in self.tickets:
            self.tickets[ticket_id]["status"] = "open"
        db.open_ticket(ticket_id)

    def close_ticket(self, ticket_id):
        if ticket_id in self.tickets:
            self.tickets[ticket_id]["status"] = "closed"
        db.close_ticket(ticket_id)

    def is_ticket_claimed(self, ticket_id):
        if ticket_id in self.tickets:
            return self.tickets[ticket_id]["closedBy"]
        ticket_data = db.get_ticket(ticket_id)
        if ticket_data:
            self.ticket_data_saver(ticket_data)
            return ticket_data.get("closed_by")
        return None

    def claim_ticket(self, ticket_id, claimer):
        if ticket_id in self.tickets:
            self.tickets[ticket_id]["closedBy"] = claimer
        db.claim_ticket(ticket_id, claimer)

    def get_feedback(self, ticket_id):
        if ticket_id not in self.feedback:
            feedback_data = db.get_feedback(ticket_id)
            if not feedback_data:
                return None
            self.feedback[ticket_id] = feedback_data
        return self.feedback[ticket_id]

    def save_feedback(self, ticket_id, rating, comment):
        db.save_feedback(ticket_id, int(rating), comment)
        entry = {"rating": int(rating), "comment": comment}
        if ticket_id in self.feedback:
            self.feedback[ticket_id].append(entry)
        else:
            self.feedback[ticket_id] = [entry]

    def save_meta(self, text, meta_message_ts, votes_message_ts):
        db.save_meta(text, meta_message_ts, votes_message_ts)
        self.metas[meta_message_ts] = {
            "votes": 0,
            "votes_message_ts": votes_message_ts,
            "text": text,
            "voters": {},
        }

    def get_meta_by_meta_ts(self, meta_message_ts):
        if meta_message_ts in self.metas:
            return self.metas[meta_message_ts]
        meta_data = db.find_meta_by_meta_ts(meta_message_ts)
        if meta_data:
            self.metas[meta_message_ts] = {
                "votes": meta_data["votes"],
                "votes_message_ts": meta_data["votes_message_ts"],
                "text": meta_data["text"],
                "voters": {},
            }
            return self.metas[meta_message_ts]
        return None

    def add_vote(self, meta_message_ts, user_id, delta):
        meta = self.get_meta_by_meta_ts(meta_message_ts)
        if not meta or {user_id: meta_message_ts} in self.ignorable:
            return None
        self.ignorable.append({user_id: meta_message_ts})
        previous = meta["voters"].get(user_id)
        if previous == delta:
            return False
        net = delta - previous if previous is not None else delta
        new_count = db.update_meta_votes(meta_message_ts, net)
        if new_count is None:
            return None
        meta["voters"][user_id] = delta
        meta["votes"] = new_count
        self.ignorable.remove({user_id: meta_message_ts})
        return new_count


cache = Cache()
