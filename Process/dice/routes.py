from flask import jsonify
from flask.views import MethodView
from flask_smorest import Blueprint
from Process.dice.model import identify_dice
from marshmallow import Schema, ValidationError
from marshmallow import fields
from Process.dice.schema import DiceInputSchema, DiceRequestSchema, DiceResultEntrySchema, ErrorSchema
import random

bp = Blueprint("dice", __name__, url_prefix="/dice", description="Dice operations")

class DiceRequestSchema(Schema):
    class Meta:
        unknown = "include"

@bp.route("/generate")
class DiceGenerate(MethodView):
    @bp.arguments(DiceRequestSchema, location="json", example={
        "0": {"dX": 6, "count": 3, "damage_type": "Piercing"},
        "1": {"dX": 10, "count": 1, "damage_type": "Fire"}
    })
    @bp.response(200, DiceResultEntrySchema(), description="Rolled dice results")
    @bp.doc(
        summary="Roll dice",
        description="Pass a dictionary of dice entries. Each key is an arbitrary identifier, each value defines the die size, count, and damage type.",
        responses={
            400: {
                "description": "Validation failed — invalid dice input",
                "content": {
                    "application/json": {
                        "example": {
                            "error": "Invalid request",
                            "details": {
                                "0": {"dX": ["Must be one of: 2, 4, 6, 8, 10, 12, 20, 100."]}
                            }
                        }
                    }
                }
            }
        }
    )
    def post(self, data):
        if not isinstance(data, dict) or not data:
            return jsonify({"error": "Invalid request", "details": "Expected a non-empty JSON object"}), 400

        if len(data) > 20:
            return jsonify({"error": "Invalid request", "details": "Too many dice types requested"}), 400

        dice_schema = DiceInputSchema()
        errors = {}
        validated = {}

        for key, value in data.items():
            if not isinstance(value, dict):
                errors[key] = ["Expected an object"]
                continue
            try:
                validated[key] = dice_schema.load(value)
            except ValidationError as e:
                errors[key] = e.messages

        if errors:
            return jsonify({"error": "Invalid request", "details": errors}), 400

        result = {}
        for key, dice in validated.items():
            values = [random.randint(1, dice["dX"]) for _ in range(dice["count"])]
            result[key] = {"damage_type": dice["damage_type"], "values": values}

        return jsonify(result)
    
@bp.route("/identify")
class DiceIdentify(MethodView):
    @bp.arguments(DiceRequestSchema, location="json")
    def post(self, data):
        from flask import jsonify
        from Process.dice.model import identify_dice_with_annotation
        from Process.camera.registry import get_camera
        import base64
        import cv2

        if not isinstance(data, dict) or not data:
            return jsonify({"error": "Invalid request"}), 400

        # Get frame from active camera
        camera = get_camera()
        if camera is None:
            return jsonify({"error": "Camera not initialized"}), 400

        frame = camera.get_frame()
        if frame is None:
            return jsonify({"error": "No frame available from camera"}), 503

        # Run inference
        try:
            result, annotated_frame = identify_dice_with_annotation(frame, data)
        except FileNotFoundError as e:
            return jsonify({"error": "Model not found", "details": str(e)}), 503
        except Exception as e:
            return jsonify({"error": "Inference failed", "details": str(e)}), 500

        # Encode annotated frame as base64 JPEG
        _, buffer = cv2.imencode('.jpg', annotated_frame)
        encoded = base64.b64encode(buffer.tobytes()).decode('utf-8')
        result["annotated_frame"] = encoded

        return jsonify(result)