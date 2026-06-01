from marshmallow import Schema, fields, validate, validates_schema, ValidationError

VALID_DICE = [2, 4, 6, 8, 10, 12, 20, 100]

class DiceInputSchema(Schema):
    dX = fields.Int(
        required=True,
        validate=validate.OneOf(VALID_DICE),
        metadata={"description": "Die size (e.g. 6 for a d6)", "example": 6}
    )
    count = fields.Int(
        required=True,
        validate=validate.Range(min=0, max=20),
        metadata={"description": "Number of dice to roll", "example": 3}
    )
    damage_type = fields.Str(
        required=True,
        metadata={"description": "Type of damage (e.g. Piercing, Fire)", "example": "Piercing"}
    )

class DiceRequestSchema(Schema):
    class Meta:
        unknown = "include"

    @validates_schema
    def validate_size(self, data, **kwargs):
        if len(data) > 20:
            raise ValidationError("Too many dice types requested")
        

class DiceResultEntrySchema(Schema):
    damage_type = fields.Str(metadata={"example": "Piercing"})
    values = fields.List(
        fields.Int(),
        metadata={"description": "List of rolled values", "example": [3, 5, 1]}
    )

class ErrorSchema(Schema):
    error = fields.Str(metadata={"example": "Invalid request"})
    details = fields.Dict(
        keys=fields.Str(),
        values=fields.Raw(),
        metadata={"example": {"0": {"dX": ["Must be one of: 2, 4, 6, 8, 10, 12, 20, 100."]}}}
    )