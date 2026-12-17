# Xác nhận người dùng hoàn tất giao dịch đầu tiên sau phục hồi trước khi đóng phiếu hỗ trợ

## 1. Mục tiêu và phạm vi

Trong dịch vụ ERP_IMPLEMENTATION, doanh nghiệp triển khai ERP từ lựa chọn giải pháp, khảo sát chênh lệch, thiết kế quy trình đến tích hợp, phân quyền, di chuyển và đối soát dữ liệu, kiểm thử liên phòng ban, nghiệm thu, chuyển đổi và hỗ trợ vận hành. Sau bàn giao, đội hỗ trợ tiếp nhận incident và khôi phục dịch vụ theo mô hình L1/L2/L3. Tuy nhiên, một dịch vụ được báo là hoạt động trở lại chưa đủ để chứng minh người dùng có thể tiếp tục công việc.

Bài học này hướng dẫn cách xác nhận người dùng hoàn tất giao dịch nghiệp vụ đầu tiên sau khi phục hồi hệ thống hoặc một thành phần quan trọng. Mục tiêu là chứng minh giao dịch đi hết phạm vi bị ảnh hưởng, dữ liệu được ghi nhận đúng, tích hợp và chứng từ liên quan nhất quán, người dùng xác nhận kết quả, rồi mới đóng phiếu hỗ trợ.

Nội dung bao gồm:
- Phân biệt phục hồi kỹ thuật với phục hồi nghiệp vụ.
- Xác định giao dịch đầu tiên cần xác nhận theo phạm vi sự cố.
- Kiểm tra giao dịch đang xử lý, pending hoặc chưa rõ trạng thái trước khi retry.
- Tổ chức người dùng thực hiện hoặc tiếp tục giao dịch có kiểm soát.
- Kiểm tra kết quả, dữ liệu, quyền, chứng từ và hệ thống liên quan.
- Thu thập xác nhận của người dùng và bằng chứng.
- Đặt điều kiện đóng ticket, xử lý ngoại lệ và escalation.
- Lưu quy trình để L1/L2/L3 có thể áp dụng nhất quán.

## 2. Nguyên tắc: dịch vụ phục hồi chưa đồng nghĩa nghiệp vụ đã phục hồi

Cần phân biệt ba mốc:

1. **Technical recovery:** hạ tầng, ứng dụng, database, interface hoặc batch đã hoạt động trở lại theo kiểm tra kỹ thuật.
2. **Business transaction validation:** một giao dịch đại diện đã được xử lý đúng trong phạm vi nghiệp vụ bị ảnh hưởng.
3. **User confirmation:** người dùng có thẩm quyền xác nhận họ nhìn thấy kết quả mong đợi và có thể tiếp tục công việc.

Phiếu hỗ trợ chỉ nên đóng khi điều kiện đóng đã được đáp ứng và bằng chứng được lưu. Nếu monitoring xanh nhưng người dùng vẫn không thể tạo đơn, không xem được chứng từ hoặc không hoàn tất được bước phê duyệt, sự cố nghiệp vụ chưa được giải quyết.

Không yêu cầu người dùng tạo giao dịch mới một cách máy móc. Nếu giao dịch bị gián đoạn có thể đã được ghi nhận ở hệ thống đích, phải tra cứu trạng thái trước để tránh tạo trùng.

## 3. Khi nào cần xác nhận giao dịch đầu tiên?

Áp dụng khi sự cố có thể ảnh hưởng đến khả năng tạo, cập nhật, phê duyệt, truyền hoặc ghi nhận giao dịch, ví dụ:
- ERP hoặc một module trọng yếu ngừng hoạt động.
- Database, application server hoặc kết nối bị gián đoạn.
- Interface giữa ERP với WMS, TMS, ngân hàng hoặc hệ thống hóa đơn bị dừng.
- Queue tồn đọng, message bị treo hoặc trạng thái giao dịch chưa rõ.
- Batch/job quan trọng được khôi phục sau khi thất bại.
- Quyền truy cập hoặc xác thực khiến người dùng không thể hoàn thành giao dịch.
- Khôi phục backup, failover hoặc disaster recovery.
- Thay đổi khẩn cấp được triển khai để khôi phục quy trình.
- Một release hoặc bản vá gây gián đoạn chức năng.

Mức xác nhận phụ thuộc tác động. Sự cố chỉ ảnh hưởng báo cáo có thể cần người dùng chạy lại truy vấn và đối chiếu số liệu; sự cố payment cần kiểm tra trạng thái ngân hàng và chứng từ tài chính; sự cố kho cần xác nhận movement và tồn thực tế.

## 4. Xác định giao dịch đại diện

Giao dịch đầu tiên cần đại diện cho chức năng bị ảnh hưởng và đủ an toàn để xác nhận. Trước khi chọn, xác định:
- Process/module và pháp nhân/site bị ảnh hưởng.
- Loại thao tác: create, change, approve, post, receive, dispatch, pay hoặc report.
- Người dùng/role có thể thực hiện.
- Dữ liệu và chứng từ cần thiết.
- Hệ thống đích và interface liên quan.
- Tác động tài chính, tồn kho hoặc pháp lý.
- Có giao dịch pending hoặc Unknown từ trước sự cố không.
- Có cần phê duyệt của Process Owner, Finance, Treasury hoặc Warehouse Owner không.

Ưu tiên giao dịch nghiệp vụ thật, hợp lệ, có giá trị và được chủ sở hữu cho phép. Không tạo một giao dịch giả hoặc payment thật chỉ để kiểm tra nếu chưa có phê duyệt và cách xử lý/đảo giao dịch.

## 5. Phân biệt giao dịch bị gián đoạn và giao dịch mới

Sau outage, người dùng có thể không biết thao tác trước đó đã được ghi nhận hay chưa. Cần phân loại:

| Trạng thái | Cách xử lý |
|---|---|
| Chưa gửi request | Người dùng có thể bắt đầu giao dịch sau khi xác nhận dịch vụ sẵn sàng. |
| Request đã gửi, chưa có ACK | Tra cứu theo business key/message ID tại hệ thống đích trước khi gửi lại. |
| Đích đã commit nhưng response bị mất | Liên kết lại chứng từ đã tạo; không tạo giao dịch mới. |
| Đích chưa ghi nhận và trạng thái đã xác minh | Retry theo quy trình được phê duyệt. |
| Đang pending trong queue | Theo dõi xử lý, không gửi thêm bản mới cùng business key. |
| Trạng thái không xác định | Giữ Unknown/Pending, điều tra và chuyển cấp; không mặc định thất bại. |
| Đã hoàn tất một phần | Xác định phần đã ghi nhận và phần còn thiếu; tiếp tục từ điểm an toàn theo quy trình. |

Business key, document ID, message ID và correlation ID phải được phân biệt. Message ID nhận diện lần truyền; business key nhận diện yêu cầu nghiệp vụ; document ID nhận diện chứng từ được tạo ở đích.

## 6. Quy trình tổng thể từ phục hồi đến đóng ticket

~~~mermaid
flowchart TD
    A["Khôi phục thành phần kỹ thuật"] --> B["Kiểm tra health, access, interface và batch"]
    B --> C["Đối chiếu pending, in-flight và Unknown transactions"]
    C --> D{"Trạng thái giao dịch đã rõ?"}
    D -->|Chưa| E["Điều tra / inquiry / escalation"]
    E --> C
    D -->|Rõ| F["Chọn giao dịch đại diện và người dùng"]
    F --> G["Người dùng thực hiện hoặc tiếp tục giao dịch"]
    G --> H["Kiểm tra chứng từ, dữ liệu và hệ thống liên quan"]
    H --> I{"Kết quả nghiệp vụ đạt?"}
    I -->|Không| J["Giữ ticket mở, tạo/ liên kết defect"]
    J --> E
    I -->|Có| K["Người dùng xác nhận kết quả"]
    K --> L{"Có bằng chứng và xác nhận?"}
    L -->|Không| M["Pending user confirmation"]
    L -->|Có| N["Cập nhật ticket và đóng theo policy"]
~~~

Mỗi bước phải có người chịu trách nhiệm và bằng chứng. Không bỏ qua bước kiểm tra trạng thái giao dịch chỉ vì người dùng muốn gửi lại nhanh.

## 7. Kiểm tra kỹ thuật trước khi mời người dùng

L1/L2 và đội kỹ thuật cần xác nhận các thành phần trong phạm vi sự cố:
- Người dùng đăng nhập được bằng tài khoản và role dự kiến.
- Ứng dụng/module phản hồi và chức năng liên quan truy cập được.
- Database, storage và kết nối phụ thuộc ở trạng thái ổn định.
- Interface endpoint, certificate và authentication hoạt động.
- Queue không còn backlog bất thường hoặc có kế hoạch drain rõ.
- Batch/job cần thiết đã chạy hoặc có lịch chạy lại.
- Error queue/dead-letter được phân loại.
- Monitoring và alert đã hoạt động.
- Không còn thao tác restore/failover chưa hoàn tất.
- Không có thay đổi khẩn cấp chưa được xác nhận hoặc rollback plan còn mở.

Health check kỹ thuật là điều kiện vào cho business validation, không phải bằng chứng thay thế giao dịch thực tế.

## 8. Đối chiếu pending, in-flight và Unknown trước khi retry

Trước khi yêu cầu người dùng thực hiện lại, lập danh sách giao dịch bị ảnh hưởng:
- Business key và source reference.
- User, partner và pháp nhân.
- Request/message/correlation ID.
- Thời điểm gửi và hệ thống nguồn.
- Trạng thái ở middleware/queue.
- Trạng thái tại ERP hoặc hệ thống đích.
- Document ID nếu đã được tạo.
- Số lần retry và kết quả từng lần.
- Giá trị, quantity và tác động tài chính/vật lý.

Đối chiếu nguồn và đích bằng khóa ổn định. Nếu đích đã tạo chứng từ, ghi nhận liên kết và hướng dẫn người dùng tiếp tục bước còn lại. Nếu đích chưa ghi nhận và trạng thái chắc chắn, dùng retry có kiểm soát. Nếu không thể xác định, chuyển sang inquiry/escalation.

Không dùng thao tác refresh màn hình làm bằng chứng giao dịch chưa tồn tại. Không xóa queue hoặc reset trạng thái để ép người dùng gửi lại khi chưa có phương án bảo toàn message.

## 9. Chọn người dùng xác nhận và phạm vi quyền

Người xác nhận cần là người thực hiện nghiệp vụ hoặc người được Process Owner chỉ định:
- Sales Key User cho sales order và billing.
- Warehouse Key User cho receipt, picking, goods issue và transfer.
- Procurement Key User cho PR/PO/GR.
- AP/AR Clerk cho invoice, credit memo và cash application.
- Treasury User cho payment và bank statement.
- Finance Key User/Controller cho journal, posting và reconciliation.
- HR/Payroll Key User nếu quy trình nhân sự thuộc scope.
- Reporting/KPI Owner cho kết quả báo cáo.

Support có thể hướng dẫn hoặc quan sát nhưng không đăng nhập thay người dùng, dùng tài khoản của người dùng hoặc thực hiện bước phê duyệt thay họ. Các thao tác đặc quyền phải tuân theo PAM, SoD và quy trình change/access.

## 10. Chuẩn bị giao dịch đầu tiên có kiểm soát

Trước khi người dùng bắt đầu:
1. Xác định ticket/incident và thời điểm phục hồi.
2. Chọn process và giao dịch đại diện.
3. Xác minh trạng thái trước đó và business key.
4. Chốt dữ liệu đầu vào, quantity/value và chứng từ tham chiếu.
5. Xác nhận user role và quyền.
6. Xác nhận môi trường là Production hay môi trường test.
7. Kiểm tra không có giao dịch khác đang sử dụng cùng business key.
8. Xác định expected result và hệ thống cần kiểm tra.
9. Thống nhất người dùng sẽ báo lại ở bước nào.
10. Ghi nhận thời gian bắt đầu và người theo dõi.

Nếu giao dịch có tác động tài chính, tồn kho, thanh toán hoặc hóa đơn pháp lý, Process Owner/Finance/Treasury/Warehouse Owner phải xác nhận cách thử phù hợp. Không dùng giá trị tùy ý hoặc khách hàng/nhà cung cấp thật nếu không được phép.

## 11. Người dùng thực hiện giao dịch và support quan sát

Người dùng thực hiện giao dịch bằng tài khoản và vai trò của mình. Support cần:
- Theo dõi trạng thái hệ thống và log liên quan.
- Ghi lại transaction ID và timestamp.
- Xác nhận response kỹ thuật và kết quả nghiệp vụ.
- Theo dõi interface/queue nếu quy trình liên hệ thống.
- Không can thiệp trực tiếp dữ liệu để làm giao dịch “pass”.
- Không yêu cầu user bấm Submit nhiều lần khi chưa rõ request trước.
- Dừng thao tác nếu phát hiện amount, partner, quantity hoặc account sai.
- Ghi nhận lỗi và giữ ticket mở nếu kết quả không đạt.

Nếu cần hỗ trợ thao tác, dùng screen-share hoặc hướng dẫn theo policy, không thu thập mật khẩu hoặc token của người dùng.

## 12. Tiêu chí xác nhận kết quả nghiệp vụ

Một giao dịch đầu tiên chỉ được coi là thành công khi các tiêu chí phù hợp với process đều đạt:

- Đúng người dùng, role và pháp nhân.
- Đúng customer/vendor/material/account và master data.
- Đúng business key và reference.
- Đúng quantity, UOM, amount, currency, tax và condition.
- Đúng trạng thái chứng từ sau thao tác.
- Chứng từ được tạo/cập nhật đúng một lần.
- Có liên kết giữa chứng từ nguồn và đích.
- Có audit trail về actor và thời điểm.
- Interface/batch liên quan hoàn tất theo hợp đồng.
- Subledger/GL/inventory/payment status được cập nhật theo quy tắc.
- Không phát sinh duplicate, missing record hoặc trạng thái Unknown.
- Người dùng nhìn thấy kết quả và xác nhận công việc tiếp tục được.

Các ngưỡng tiền, thời gian, quantity và SLA phải theo policy/requirement đã phê duyệt; không tự đặt ngưỡng chung cho mọi module.

## 13. Xác nhận theo quy trình Order-to-Cash

Với O2C, kiểm tra theo phạm vi sự cố:
- Sales order có đúng customer, company code, item, price, quantity và payment terms.
- Credit check/release đúng policy và audit.
- Reservation/picking/dispatch khớp item, location, lot và quantity.
- Goods issue chỉ ghi nhận một lần.
- TMS/POD có actual receipt và approved promised time phù hợp.
- Billing tham chiếu đúng delivery và không lập trùng.
- Return/credit memo tham chiếu chứng từ gốc.
- Cash receipt được phân bổ đúng customer/invoice.
- AR open item và GL được cập nhật đúng.
- Người dùng xác nhận có thể hoàn thành bước tiếp theo trong quy trình.

Nếu sự cố chỉ ảnh hưởng billing, không nhất thiết chạy lại toàn bộ O2C, nhưng cần xác nhận các điều kiện đầu vào và chứng từ giao hàng mà billing phụ thuộc.

## 14. Xác nhận theo quy trình Procure-to-Pay

Với P2P, kiểm tra:
- PR/PO đúng requester, vendor, company code, item, quantity và price.
- Approval workflow đúng người và đúng thứ tự.
- Goods receipt cập nhật tồn đúng một lần.
- Invoice matching đối chiếu PO/GR/invoice theo tolerance đã duyệt.
- AP open item và due date đúng.
- Payment proposal không chứa khoản đã thanh toán.
- Payment instruction có trạng thái ngân hàng rõ.
- Bank statement/confirmation được đối chiếu.
- Không retry payment Unknown khi chưa tra cứu debit.
- Người dùng xác nhận có thể tiếp tục quy trình theo nhiệm vụ.

Đối với payment, thông báo ngân hàng đã nhận file không đồng nghĩa tiền đã được debit. Phải dùng trạng thái và bằng chứng ngân hàng theo hợp đồng tích hợp.

## 15. Xác nhận theo quy trình Record-to-Report và tài chính

Với R2R:
- Journal có đúng ledger, company code, period, account và dimension.
- Debit/credit cân theo quy tắc.
- Posting date thuộc kỳ cho phép.
- Subledger và GL khớp.
- Reversal/correction có tham chiếu chứng từ gốc.
- Không post lại journal đã commit chỉ vì response bị mất.
- Report/close status được cập nhật.
- Finance Owner xác nhận số liệu và khả năng tiếp tục close.

Không yêu cầu người dùng tạo journal tùy ý để thử sau phục hồi. Chọn giao dịch hợp lệ đã được phê duyệt hoặc bài kiểm tra read-only phù hợp.

## 16. Xác nhận theo quy trình kho và sản xuất

Với Inventory/Warehouse:
- Receipt/issue/transfer gắn đúng material, plant, warehouse và location.
- Lot/serial, stock status và UOM chính xác.
- Quantity on-hand, available và reserved khớp expected.
- Movement document được tạo đúng một lần.
- WMS/ERP message có correlation và trạng thái cuối.
- Không có queue duplicate hoặc movement pending không rõ.
- Physical handling đã được xác nhận nếu giao dịch liên quan hàng thực tế.

Với Production:
- Production order và version hợp lệ.
- Component issue, confirmation và goods receipt đúng quantity.
- Backflush không chạy hai lần.
- Batch/serial traceability còn nguyên.
- Costing/settlement cập nhật theo policy.
- Production Supervisor xác nhận có thể tiếp tục công việc.

## 17. Xác nhận báo cáo và truy cập

Nếu sự cố ảnh hưởng reporting hoặc analytics:
- User đăng nhập bằng role phù hợp.
- Filter, company code, period và as-of date đúng.
- Refresh timestamp/watermark đạt SLA đã duyệt.
- KPI và total đối chiếu với nguồn.
- Drill-down tới chứng từ nguồn hoạt động.
- Không nhân đôi hoặc bỏ sót dữ liệu sau replay.
- Row-level/data access không vượt phạm vi.
- Người dùng xác nhận báo cáo phục vụ được quyết định nghiệp vụ.

Nếu chức năng bị ảnh hưởng là read-only, giao dịch đầu tiên có thể là truy vấn hoặc drill-down đại diện; ghi rõ đây là validation read-only, không tạo giao dịch ghi.

## 18. Người dùng phải xác nhận điều gì?

Yêu cầu người dùng xác nhận cụ thể, tránh câu hỏi chung “đã ổn chưa?”. Có thể hỏi:
- Bạn đã đăng nhập bằng đúng tài khoản và role chưa?
- Bạn đã hoàn tất bước nghiệp vụ được giao chưa?
- Mã giao dịch/chứng từ là gì?
- Quantity, amount, partner và trạng thái có đúng không?
- Bạn có nhìn thấy chứng từ ở bước tiếp theo hoặc hệ thống liên quan không?
- Có thông báo lỗi, pending hoặc dữ liệu thiếu nào còn xuất hiện không?
- Bạn có thể tiếp tục công việc bình thường trong phạm vi sự cố không?
- Có cần giữ ticket mở để theo dõi thêm không?

Xác nhận phải gắn với transaction ID và kết quả cụ thể. “Ứng dụng đã mở được” không đủ để xác nhận một giao dịch tài chính đã hoàn tất.

## 19. Bằng chứng cần lưu trong ticket

Evidence package tối thiểu:
- Incident/ticket ID và liên kết problem/change nếu có.
- Service, module, process, site và môi trường.
- Thời điểm phát hiện, phục hồi kỹ thuật và xác nhận nghiệp vụ.
- Build/configuration hoặc release liên quan nếu cần.
- User ID/role; không lưu mật khẩu hoặc token.
- Business key, transaction/document ID.
- Source/message/correlation ID nếu có tích hợp.
- Expected result và actual result.
- Timestamp/timezone.
- Log, screenshot, report hoặc reconciliation reference.
- Kết quả kiểm tra duplicate, pending và Unknown.
- Tên/vai trò người xác nhận và nội dung xác nhận.
- Defect/exception còn mở, owner và due date.
- Quyết định đóng ticket và người đóng.

Screenshot là bằng chứng bổ trợ. Với giao dịch tài chính hoặc tích hợp, cần chứng từ, log và đối chiếu ở hệ thống đích; không chỉ dựa vào màn hình báo thành công.

## 20. Vai trò và trách nhiệm trong quá trình xác nhận

| Vai trò | Trách nhiệm |
|---|---|
| L1 Service Desk | Tiếp nhận ticket, xác minh người dùng, thu thập transaction ID, điều phối và ghi xác nhận. |
| L2 Application/Process Support | Kiểm tra trạng thái ứng dụng, chứng từ, dữ liệu và hỗ trợ user thực hiện. |
| L3 Engineering/Vendor | Điều tra code, database, middleware hoặc lỗi nền tảng phức tạp. |
| Integration Owner | Xác nhận message, queue, retry, correlation và trạng thái hệ thống đích. |
| Process Owner | Xác nhận giao dịch đại diện và kết quả nghiệp vụ. |
| Data/Finance Owner | Xác nhận dữ liệu, số dư, subledger và GL khi có tác động. |
| Security/IAM Owner | Xác nhận quyền, SoD và truy cập khi liên quan. |
| End User/Key User | Thực hiện hoặc tiếp tục giao dịch và xác nhận kết quả nhìn thấy. |
| Incident Manager/Service Owner | Điều phối quyết định phục hồi, escalation và đóng ticket theo policy. |

Người thực hiện thao tác không tự phê duyệt ngoại lệ vượt thẩm quyền. Người đóng ticket phải kiểm tra đủ xác nhận và bằng chứng theo quy trình ITSM.

## 21. Điều kiện đóng ticket

Ticket chỉ được đóng khi tất cả điều kiện áp dụng đều đạt:
- Dịch vụ và chức năng bị ảnh hưởng đã phục hồi.
- Giao dịch pending/in-flight/Unknown đã được xử lý hoặc có ticket riêng với owner và trạng thái rõ.
- Người dùng đã hoàn tất giao dịch đại diện hoặc tiếp tục thành công giao dịch bị gián đoạn.
- Chứng từ và dữ liệu đích khớp expected result.
- Không có duplicate hoặc tác động tài chính/vật lý ngoài ý muốn.
- Interface, batch và hệ thống phụ thuộc đã hoàn tất trong phạm vi cần thiết.
- Người dùng hoặc đại diện nghiệp vụ có thẩm quyền xác nhận.
- Bằng chứng được lưu trong ticket.
- Defect/problem/change còn lại được liên kết và có owner.
- Workaround, giới hạn và theo dõi sau đóng được thông báo.
- Ticket được cập nhật resolution code, category, cause và closure note theo ITSM.

Nếu tổ chức cho phép đóng incident khi problem/defect dài hạn còn mở, phải tách ticket và ghi rõ incident đã được khôi phục ở mức dịch vụ nào; không được tuyên bố mọi nguyên nhân gốc đã được xử lý.

## 22. Khi người dùng chưa thể xác nhận

Có thể người dùng vắng mặt, không có giao dịch phù hợp hoặc cần chờ chu kỳ tiếp theo. Khi đó:
- Giữ ticket ở trạng thái Pending User Confirmation hoặc trạng thái tương đương.
- Ghi người cần xác nhận và thời hạn phản hồi.
- Ghi bằng chứng kỹ thuật hiện có và giới hạn chưa được kiểm chứng.
- Thông báo rõ chức năng nào đã phục hồi và phần nào còn chờ xác nhận.
- Chỉ định Process Owner hoặc Key User thay thế nếu policy cho phép.
- Không tự ghi “user confirmed” thay người dùng.
- Escalate nếu việc chờ ảnh hưởng SLA hoặc hoạt động kinh doanh.

Nếu ITSM có chính sách tự đóng sau thời hạn không phản hồi, phải tuân thủ quy định thông báo, reopen window và lý do đóng; trạng thái xác nhận nghiệp vụ vẫn phải phản ánh đúng sự thật. Không coi im lặng là bằng chứng người dùng đã hoàn tất giao dịch.

## 23. Khi giao dịch đầu tiên thất bại

Nếu giao dịch không đạt:
1. Dừng thao tác tiếp theo có thể tạo thêm tác động.
2. Ghi actual result, timestamp, business key và document ID.
3. Xác định lỗi thuộc kỹ thuật, dữ liệu, quyền, quy trình hay đào tạo.
4. Kiểm tra xem giao dịch đã ghi một phần ở hệ thống đích chưa.
5. Mở hoặc liên kết defect/problem/incident phù hợp.
6. Xác định workaround an toàn và owner phê duyệt.
7. Sửa nguyên nhân hoặc khôi phục dependency.
8. Chạy lại theo test/retry plan đã được duyệt.
9. Yêu cầu người dùng xác nhận lại kết quả.
10. Chỉ đóng khi điều kiện đóng được đáp ứng.

Không chạy lặp giao dịch để “thử xem lần sau có được không” nếu chưa xác minh tác động lần trước. Nếu transaction đã commit nhưng response lỗi, cần tra cứu và liên kết chứng từ hiện có.

## 24. Giao dịch có tác động tài chính hoặc vật lý

Một số giao dịch cần kiểm soát bổ sung:
- Payment: xác nhận debit/credit từ ngân hàng, payment reference và statement trước khi retry.
- Invoice/e-invoice: xác nhận số hóa đơn, trạng thái phát hành và quy định hủy/điều chỉnh.
- Goods issue/receipt: xác nhận movement và hàng thực tế, tránh xuất/nhập trùng.
- Journal: kiểm tra posting document, period, reversal và GL.
- Payroll: kiểm tra kỳ lương, đối tượng nhận và trạng thái thanh toán.
- Tax/reporting: xác nhận dữ liệu nộp, kỳ và receipt từ hệ thống tiếp nhận.

Nếu cần một giao dịch test, dùng môi trường test hoặc dữ liệu/đối tượng được phê duyệt. Nếu đã tạo giao dịch thật theo yêu cầu nghiệp vụ, mọi reversal hoặc cleanup phải có chứng từ và phê duyệt hợp lệ.

## 25. Giao tiếp với người dùng và bên liên quan

Thông báo phục hồi cần nêu:
- Dịch vụ/chức năng nào đã được khôi phục.
- Thời điểm có thể tiếp tục sử dụng.
- Giao dịch nào cần kiểm tra trạng thái trước khi gửi lại.
- Các bước người dùng cần thực hiện.
- Kênh liên hệ nếu gặp lỗi.
- Phạm vi còn theo dõi hoặc hạn chế tạm thời.
- Cách xác nhận hoàn tất và mã ticket.

Không gửi thông báo “đã khắc phục hoàn toàn” khi business validation chưa hoàn tất. Dùng ngôn ngữ rõ: “dịch vụ đã phục hồi về kỹ thuật; vui lòng xác minh giao dịch X hoặc liên hệ hỗ trợ nếu trạng thái chưa rõ”.

## 26. Theo dõi sau giao dịch đầu tiên

Sau khi user xác nhận, theo dõi một khoảng thời gian hoặc số chu kỳ theo mức rủi ro đã thống nhất:
- Có incident cùng nguyên nhân tái diễn không?
- Queue hoặc batch có backlog mới không?
- Giao dịch sau đó có đi hết quy trình không?
- Dữ liệu có đối chiếu được không?
- Có duplicate hoặc trạng thái Unknown không?
- Có suy giảm hiệu năng hoặc lỗi quyền không?

Nếu phát sinh lỗi cùng nguyên nhân, mở lại incident hoặc tạo problem theo policy và đánh giá re-entry hypercare/escalation. Không kéo dài theo dõi vô hạn; thời gian và metric phải được xác định theo mức độ sự cố.

## 27. KPI đánh giá quy trình xác nhận sau phục hồi

Chỉ số tham chiếu:
- Tỷ lệ ticket có user/business confirmation trước khi đóng.
- Thời gian từ technical recovery tới first successful business transaction.
- Tỷ lệ giao dịch đầu tiên đạt ngay lần đầu.
- Số lần retry trước khi tra cứu trạng thái.
- Số duplicate transaction sau phục hồi.
- Số ticket reopen trong cửa sổ theo dõi.
- Tỷ lệ ticket có đầy đủ transaction ID và evidence.
- Tỷ lệ giao dịch Unknown được xử lý trong SLA.
- Thời gian từ user confirmation tới ticket closure.
- Tỷ lệ incident được route đúng Process/Application Owner.

Ngưỡng KPI phải được Service Owner và Service Management Owner phê duyệt. Không dùng số lượng ticket đóng nhanh làm mục tiêu nếu làm giảm chất lượng xác nhận.

## 28. Mẫu checklist xác nhận giao dịch đầu tiên

- [ ] Ticket/incident và phạm vi sự cố được xác định.
- [ ] Technical recovery được xác nhận bởi owner.
- [ ] User login và role hoạt động.
- [ ] Interface, queue, batch và dependency liên quan được kiểm tra.
- [ ] Pending/in-flight/Unknown transactions được đối chiếu.
- [ ] Business key được xác minh trước khi retry.
- [ ] Giao dịch đại diện và user xác nhận được chỉ định.
- [ ] Expected result, dữ liệu và hệ thống đích được xác định.
- [ ] Người dùng thực hiện/tiếp tục giao dịch bằng tài khoản của mình.
- [ ] Transaction/document ID và timestamp được ghi.
- [ ] Quantity/value/status và hậu điều kiện khớp.
- [ ] Không có duplicate hoặc tác động không mong muốn.
- [ ] Người dùng xác nhận kết quả cụ thể.
- [ ] Evidence được lưu trong ticket.
- [ ] Defect/exception còn lại có owner và ticket liên kết.
- [ ] Closure note, resolution code và thông báo được cập nhật.

## 29. Mẫu nội dung ticket và xác nhận của người dùng

~~~text
Incident / Support Ticket ID:
Service / Module / Process:
Legal Entity / Site:
Incident start:
Technical recovery timestamp:
Affected function:
Environment / Release:

Technical validation:
- Application / platform:
- Database / dependency:
- Interface / queue / batch:
- Access / role:
- Monitoring / alert:

Interrupted transaction:
Business key:
Source / message / correlation ID:
Target document ID (if exists):
Previous status:
Inquiry / retry decision:

First business transaction after recovery:
Transaction type:
User / role:
Business key:
Transaction / document ID:
Start / completion timestamp:
Expected result:
Actual result:
Data / amount / quantity checks:
Downstream system checks:
Duplicate / pending / Unknown check:

User confirmation:
- User name / role:
- Confirmation timestamp:
- Confirmed result:
- Remaining issue or limitation:

Evidence references:
Related defect / problem / change:
Follow-up owner / due date:
Ticket status:
Resolution code:
Closure note:
Closed by / timestamp:
~~~

Mẫu phải được điều chỉnh theo ITSM và quy trình bảo vệ dữ liệu. Không ghi password, token hoặc dữ liệu nhạy cảm không cần thiết.

## 30. Ví dụ tình huống: interface phục hồi nhưng giao dịch chưa rõ

Một Sales Key User gửi sales order qua tích hợp. ERP đã tạo chứng từ nhưng middleware mất response. Sau khi interface phục hồi, người dùng chỉ thấy timeout.

Cách xử lý:
1. L1 giữ ticket mở và lấy business key, partner, source message ID.
2. Integration L2 tra cứu queue và ERP theo business key/correlation ID.
3. ERP xác nhận đã có sales order; ghi target document ID.
4. L2 kiểm tra customer, item, quantity, amount và trạng thái order.
5. L1 thông báo người dùng không gửi lại lệnh tạo mới.
6. Người dùng mở sales order đã tạo, xác nhận thông tin và tiếp tục bước nghiệp vụ được phép.
7. Warehouse/Sales Process Owner xác nhận nếu bước tiếp theo thuộc phạm vi.
8. Lưu log, chứng từ và xác nhận của user trong ticket.
9. Đóng incident khi các điều kiện closure đạt; nếu nguyên nhân mất response chưa được sửa, liên kết problem/defect có owner.

Kết quả: một sales order duy nhất được sử dụng tiếp; không tạo order thứ hai chỉ vì người dùng không nhận ACK ban đầu.

## 31. Quản trị chất lượng và cải tiến quy trình

Sau mỗi incident có xác nhận giao dịch đầu tiên:
- Rà soát ticket có đủ thông tin và bằng chứng không.
- Xem có bước nào khiến user retry không an toàn không.
- Cập nhật runbook tra cứu transaction Unknown.
- Cập nhật knowledge article và hướng dẫn người dùng.
- Bổ sung monitoring nếu không phát hiện được lỗi.
- Cập nhật automation/retry policy khi cần.
- Đánh giá đào tạo L1/L2 và key user.
- Ghi nhận root cause, preventive action và owner.
- Theo dõi action tới khi hoàn thành.

Không biến một workaround thành hướng dẫn lâu dài nếu chưa được Process/Control Owner phê duyệt.

## 32. Checklist điều kiện đóng phiếu hỗ trợ

- [ ] Chức năng kỹ thuật đã phục hồi và được owner xác nhận.
- [ ] Giao dịch bị gián đoạn có trạng thái rõ ràng.
- [ ] Không còn retry mù hoặc giao dịch Unknown không có owner.
- [ ] Người dùng đã hoàn tất hoặc tiếp tục giao dịch đại diện.
- [ ] Chứng từ đích và dữ liệu liên quan được kiểm tra.
- [ ] Không có duplicate, mất dữ liệu hoặc sai lệch trọng yếu.
- [ ] Người dùng hoặc đại diện nghiệp vụ xác nhận kết quả.
- [ ] Bằng chứng được lưu và truy vết từ ticket.
- [ ] Defect/problem còn mở được liên kết và phân công.
- [ ] Workaround/giới hạn được thông báo.
- [ ] Closure note và resolution code phản ánh đúng tình trạng.
- [ ] Có follow-up/reopen path nếu lỗi tái diễn.

**Kết luận:** phiếu hỗ trợ sau phục hồi chỉ nên đóng khi có bằng chứng cả về kỹ thuật và nghiệp vụ. Người dùng hoặc đại diện nghiệp vụ phải hoàn tất hoặc tiếp tục thành công một giao dịch đại diện, kiểm tra được chứng từ và dữ liệu ở hệ thống liên quan, rồi xác nhận kết quả cụ thể. Trước khi retry, đội hỗ trợ phải tra cứu giao dịch pending hoặc Unknown để tránh tạo trùng. Khi người dùng chưa xác nhận, trạng thái cần phản ánh đúng là đang chờ xác nhận; khi giao dịch thất bại, ticket phải tiếp tục được điều tra hoặc liên kết defect. Cách làm này giúp bảo đảm hệ thống thực sự phục vụ lại công việc, giữ được dấu vết kiểm toán và chuyển giao xử lý rõ ràng giữa L1, L2, L3 và các owner nghiệp vụ.
