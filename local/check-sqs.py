"""TF-10 전용 임시 Queue로 송수신·삭제·재전달·DLQ를 실제 LocalStack에서 검증합니다."""

import argparse
import json
import time
from uuid import uuid4

from botocore.exceptions import BotoCoreError, ClientError

from local_sqs import create_local_sqs


def receive(client, url: str) -> list[dict]:
    """메시지 본문을 출력하지 않고 재전달 횟수를 확인합니다."""
    return client.receive_message(
        QueueUrl=url, MaxNumberOfMessages=1, WaitTimeSeconds=1,
        MessageSystemAttributeNames=["ApproximateReceiveCount"],
    ).get("Messages", [])


def verify(client, *, fifo: bool, deadline_seconds: int) -> None:
    # 업무 Queue와 겹치지 않는 임시 이름만 만들고 검증 후 해당 Queue만 제거합니다.
    suffix = ".fifo" if fifo else ""
    prefix = "tf10-check-" + uuid4().hex
    created = []
    attributes = {"FifoQueue": "true"} if fifo else {}
    try:
        dlq = client.create_queue(QueueName=prefix + "-dlq" + suffix, Attributes=attributes)["QueueUrl"]
        created.append(dlq)
        arn = client.get_queue_attributes(QueueUrl=dlq, AttributeNames=["QueueArn"])["Attributes"]["QueueArn"]
        # 아래 수치는 검증용 임시 Queue에만 적용하며 업무 큐 정책을 확정하지 않습니다.
        source = client.create_queue(QueueName=prefix + suffix, Attributes=attributes | {
            "VisibilityTimeout": "2",
            "RedrivePolicy": json.dumps({"deadLetterTargetArn": arn, "maxReceiveCount": "3"}),
        })["QueueUrl"]
        created.append(source)

        def send(kind):
            event = {"event_id": str(uuid4()), "event_type": "LocalSqsProbe", "probe": kind}
            options = {"MessageGroupId": "tf10-probe", "MessageDeduplicationId": event["event_id"]} if fifo else {}
            client.send_message(QueueUrl=source, MessageBody=json.dumps(event), **options)
            return event

        def wait_one(url):
            end = time.monotonic() + deadline_seconds
            while time.monotonic() < end:
                messages = receive(client, url)
                if messages:
                    return messages[0]
            raise RuntimeError("검증 메시지 수신 제한 시간을 초과했습니다.")

        expected = send("delete")
        message = wait_one(source)
        if json.loads(message["Body"]) != expected:
            raise RuntimeError("송수신 메시지가 일치하지 않습니다.")
        client.delete_message(QueueUrl=source, ReceiptHandle=message["ReceiptHandle"])
        if receive(client, source):
            raise RuntimeError("삭제한 메시지가 다시 수신됐습니다.")
        print("발행·수신·삭제 확인")

        expected = send("redelivery-and-dlq")
        first = wait_one(source)
        # 첫 수신을 삭제하지 않고 가시성을 즉시 복구해 같은 메시지의 재전달을 확인합니다.
        client.change_message_visibility(QueueUrl=source, ReceiptHandle=first["ReceiptHandle"], VisibilityTimeout=0)
        second = wait_one(source)
        if first["MessageId"] != second["MessageId"] or int(second["Attributes"]["ApproximateReceiveCount"]) < 2:
            raise RuntimeError("메시지 재전달을 확인하지 못했습니다.")
        print("미삭제 메시지 재전달 확인")
        client.change_message_visibility(QueueUrl=source, ReceiptHandle=second["ReceiptHandle"], VisibilityTimeout=0)

        end = time.monotonic() + deadline_seconds
        while time.monotonic() < end:
            # 실패를 반복해 source의 redrive 조건을 충족시킵니다. 새 메시지를 발행하지 않습니다.
            for item in receive(client, source):
                client.change_message_visibility(QueueUrl=source, ReceiptHandle=item["ReceiptHandle"], VisibilityTimeout=0)
            messages = receive(client, dlq)
            if messages:
                if json.loads(messages[0]["Body"]) != expected:
                    raise RuntimeError("DLQ 메시지가 일치하지 않습니다.")
                client.delete_message(QueueUrl=dlq, ReceiptHandle=messages[0]["ReceiptHandle"])
                print("수신 실패 반복 후 DLQ 이동 확인")
                return
        raise RuntimeError("DLQ 이동 제한 시간을 초과했습니다.")
    finally:
        # 이 실행에서 만든 임시 Queue만 정리하며 기존 Queue·DB·PVC는 건드리지 않습니다.
        for url in reversed(created):
            client.delete_queue(QueueUrl=url)


def main():
    parser = argparse.ArgumentParser(description="실제 AWS에 연결하지 않는 LocalStack SQS 통합 검증")
    parser.add_argument("--endpoint-url", required=True)
    parser.add_argument("--queue-type", choices=["standard", "fifo"], required=True)
    parser.add_argument("--deadline-seconds", type=int, required=True)
    options = parser.parse_args()
    if options.deadline_seconds <= 0:
        parser.error("검증 제한 시간은 양수여야 합니다.")
    client = create_local_sqs(options.endpoint_url)
    try:
        verify(client, fifo=options.queue_type == "fifo", deadline_seconds=options.deadline_seconds)
    finally:
        client.close()


if __name__ == "__main__":
    try:
        main()
    except (BotoCoreError, ClientError, RuntimeError, ValueError):
        raise SystemExit("SQS 검증 실패: LocalStack 연결·로그·검증 설정을 확인해 주세요. 원문은 출력하지 않습니다.") from None
