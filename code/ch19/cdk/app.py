"""19장: CDK(파이썬) 맛보기. 19.5절에서 AWS CLI로 만든 GitHub용 OIDC 공급자와 역할을 코드로 적는다.
실행: npx aws-cdk@2.1149.0 synth -c owner=vivace-ai -c owner_id=… -c repo=helpy-ci-practice -c repo_id=…
(cdk synth는 CloudFormation 템플릿만 만든다. AWS에는 아무것도 만들지 않는다)
"""
import aws_cdk as cdk
from aws_cdk import aws_ecr as ecr
from aws_cdk import aws_iam as iam
from constructs import Construct


class HelpyCiStack(cdk.Stack):
    def __init__(self, scope: Construct, name: str, **kwargs):
        super().__init__(scope, name, **kwargs)
        c = self.node.try_get_context
        sub = f"repo:{c('owner')}@{c('owner_id')}/{c('repo')}@{c('repo_id')}:ref:refs/heads/main"

        github = iam.OidcProviderNative(             # GitHub를 믿을 수 있는 신분 발급처로 등록
            self, "GitHub", url="https://token.actions.githubusercontent.com",
            client_ids=["sts.amazonaws.com"])

        role = iam.Role(                             # 그 저장소의 main 브랜치만 빌릴 수 있는 역할
            self, "GitHubActions", role_name="helpy-github-actions",
            assumed_by=iam.WebIdentityPrincipal(github.oidc_provider_arn, conditions={
                "StringEquals": {"token.actions.githubusercontent.com:aud": "sts.amazonaws.com",
                                 "token.actions.githubusercontent.com:sub": sub}}))

        repo = ecr.Repository.from_repository_name(self, "Helpy", "helpy")   # 10장에서 만든 창고
        repo.grant_push(role)                        # 그 창고에 이미지를 올리는 권한만


app = cdk.App()
HelpyCiStack(app, "HelpyCi")
app.synth()
