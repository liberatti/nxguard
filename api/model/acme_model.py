from marshmallow import EXCLUDE, Schema, fields


class ChallengeSchema(Schema):
    class Meta:
        unknown = EXCLUDE

    _id = fields.Integer()
    key = fields.String()
    content = fields.String()
    issued = fields.DateTime()
