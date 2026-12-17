# Kiểm tra smoke test bằng các giao dịch trọng yếu

## 1. Mục tiêu của smoke test trong cutover ERP

Smoke test là vòng kiểm tra nhanh, có phạm vi kiểm soát, được thực hiện sau khi triển khai build/cấu hình hoặc mở hệ thống ở một mốc chuyển đổi. Mục tiêu là xác nhận các thành phần thiết yếu đã sẵn sàng và một số giao dịch đại diện có thể đi qua đúng đường xử lý trước khi cho phép người dùng mở rộng hoạt động.

Trong cutover ERP, smoke test giúp trả lời những câu hỏi thực tế:

- Người dùng đúng role có đăng nhập và truy cập đúng pháp nhân/phạm vi không?
- Dữ liệu chủ, số dư và khoản mở trọng yếu có xuất hiện đúng không?
- Các giao dịch thiết yếu có thể được tạo, kiểm tra, ghi nhận hoặc truy vấn đúng không?
- Hệ thống có kết nối được với các thành phần cần thiết không?
- Chứng từ và số liệu có đi đúng tới sổ phụ, sổ cái, kho hoặc hệ thống liên quan không?
- Có dấu hiệu trùng dữ liệu, sai khóa, sai pháp nhân hoặc sai số tiền không?
- Nếu smoke test thất bại, nhóm dự án có đủ thời gian và bằng chứng để sửa, hoãn hoặc quay lui không?

Smoke test phải được thiết kế theo mức rủi ro và cửa sổ cutover. Một giao dịch đại diện cần đủ để xác nhận đường xử lý quan trọng, nhưng không được tạo thêm tác động tài chính hoặc vận hành không kiểm soát. Ở môi trường thử có thể đặt lại, nhóm có thể thực hiện giao dịch có ghi sổ để xác nhận end-to-end. Trên production, ưu tiên kiểm tra read-only, giao dịch được phê duyệt và có thể đảo hợp lệ; không tự tạo thanh toán, hóa đơn điện tử hoặc thay đổi tồn kho thật chỉ để thử.

Trong dịch vụ ERP_IMPLEMENTATION, smoke test là một cổng kiểm soát sau chuyển đổi dữ liệu, triển khai cấu hình và khởi động tích hợp. Kết quả cần kết hợp xác nhận kỹ thuật, đối chiếu nghiệp vụ và quyết định vận hành.

### Kết quả học tập

Sau bài học, người học có thể:

- Phân biệt smoke test với migration reconciliation, SIT, UAT và regression testing.
- Chọn giao dịch trọng yếu theo rủi ro và mục tiêu mở hệ thống.
- Thiết kế smoke test có precondition, dữ liệu, expected result và tiêu chí dừng.
- Kiểm tra các nhóm số dư và giao dịch đại diện mà không làm sai lệch ảnh chốt.
- Phát hiện lỗi mapping dù tổng số dư hoặc trial balance vẫn cân.
- Tính cửa sổ sửa lỗi và quay lui để xác định mốc quyết định.
- Thu thập bằng chứng và phối hợp ký xác nhận giữa Finance, Warehouse, Operations và Steering Committee.

## 2. Smoke test là gì và không phải là gì?

| Hoạt động | Mục tiêu | Phạm vi |
|---|---|---|
| Smoke test | Xác nhận hệ thống và các đường giao dịch trọng yếu đủ điều kiện hoạt động | Tập nhỏ giao dịch đại diện, kiểm tra nhanh |
| Migration reconciliation | Chứng minh dữ liệu nguồn đã được chuyển đổi đầy đủ, chính xác và không trùng | Control totals, khóa, số lượng, tiền, quan hệ và bản ghi lỗi |
| SIT | Xác nhận các hệ thống và thành phần tích hợp đúng | Interface, API, message, mapping, retry và business response |
| UAT | Xác nhận người dùng có thể hoàn thành quy trình nghiệp vụ | Kịch bản đầu-cuối, happy path và ngoại lệ |
| Regression test | Phát hiện tác động ngoài dự kiến của thay đổi | Các chức năng/phụ thuộc được chọn theo impact analysis |
| Operational readiness | Xác nhận tổ chức có thể vận hành và hỗ trợ | Nhân sự trực, monitoring, runbook, phục hồi và escalation |

Smoke test có thể gọi một số kiểm tra từ các hoạt động trên, nhưng không thay thế chúng. Ví dụ, kiểm tra một khoản phải thu có đúng khách hàng và đúng số tiền là một smoke check đại diện; nó không thay thế việc đối chiếu toàn bộ danh sách open items.

Một thông báo đăng nhập thành công không đủ để kết luận hệ thống sẵn sàng. Cần xác nhận các giao dịch và dữ liệu trọng yếu có ý nghĩa nghiệp vụ.

## 3. Vị trí của smoke test trong trình tự cutover

Smoke test thường được thực hiện sau khi các bước chuyển đổi dữ liệu và khởi động thành phần nền đã hoàn thành ở mức cần thiết, nhưng trước khi mở rộng cho người dùng.

Trình tự tham khảo:

1. Khóa giao dịch nguồn, dừng tác vụ nền và giao diện theo kế hoạch.
2. Chụp ảnh số dư nguồn, ghi nhận thời điểm cut-off và xác nhận bản phục hồi.
3. Chuẩn hóa, chuyển đổi và nạp dữ liệu theo thứ tự phụ thuộc.
4. Chạy kiểm tra kỹ thuật, kiểm tra log và trạng thái interface/job.
5. Đối chiếu dữ liệu, khóa, số lượng, tiền và số dư theo từng đối tượng.
6. Chạy smoke test bằng giao dịch trọng yếu trong môi trường/điều kiện được phê duyệt.
7. Đánh giá kết quả, rủi ro còn lại và thời gian dự phòng.
8. Nhận xác nhận nghiệp vụ và quyết định Go, Hold, Rollback hoặc Postpone.
9. Mở giao dịch theo lệnh điều phối và theo dõi sau mở hệ thống.

Không chạy giao dịch làm thay đổi số dư trước khi đã lưu ảnh chốt hoặc chưa có cách phân biệt giao dịch thử với dữ liệu cutover. Nếu smoke test được thực hiện trên bản sao có thể đặt lại, phải lưu mã bản sao, thời điểm và cách loại giao dịch thử khỏi biên bản số dư chốt.

## 4. Nguyên tắc chọn giao dịch trọng yếu

Không cần chạy toàn bộ nghiệp vụ trong smoke test. Cần chọn một tập nhỏ có thể phát hiện rủi ro lớn và xác nhận đường đi thiết yếu.

### 4.1. Tiêu chí lựa chọn

- **Criticality:** giao dịch có ảnh hưởng tới tiền, sổ cái, tồn kho, giao hàng hoặc quyền truy cập không?
- **Representativeness:** giao dịch có đại diện cho quy trình và cấu hình thực tế không?
- **Dependency:** giao dịch có xác nhận được master data, role, workflow, interface và posting liên quan không?
- **Detectability:** nếu sai, có thể phát hiện ngay bằng chứng từ và đối chiếu không?
- **Reversibility:** giao dịch có thể đảo/reset an toàn không?
- **Time:** có thể hoàn thành và xác minh trong cửa sổ cutover không?
- **Coverage:** tập giao dịch có bao phủ các pháp nhân, kho, currency hoặc chiều dữ liệu quan trọng không?

### 4.2. Nhóm giao dịch thường cần xem xét

| Nhóm | Kiểm tra đại diện |
|---|---|
| Identity/access | Đăng nhập bằng persona, truy cập đúng company code và chức năng |
| Master data | Tra cứu đúng supplier, customer, material và mapping |
| Accounts receivable | Mở đúng khách hàng, chứng từ, hạn thanh toán và số dư |
| Accounts payable | Mở đúng supplier, invoice, due date và trạng thái thanh toán |
| Inventory | Tra cứu đúng material, plant, storage location, batch và quantity |
| Fixed assets | Tra cứu nguyên giá, hao mòn và giá trị còn lại |
| Cash/bank | Đối chiếu số dư tiền gửi với số dư đã xác nhận |
| General ledger | Kiểm tra tài khoản đối chiếu và trial balance |
| Integration | Xác nhận kết nối, business response và trạng thái message |
| Operations | Job, queue, monitoring, backup/restore và người trực |

Chọn nhóm nào phụ thuộc phạm vi triển khai. Không phải mọi dự án đều cần chạy tất cả giao dịch; nhưng các số dư và quy trình trọng yếu thuộc phạm vi phải có bằng chứng.

## 5. Thiết kế một smoke test có thể kiểm chứng

Mỗi test case nên có các trường:

| Trường | Nội dung |
|---|---|
| Test ID | Mã duy nhất |
| Objective | Rủi ro/đường xử lý cần xác nhận |
| Process | AR, AP, Inventory, FA, GL, Bank, Integration… |
| Environment/copy | Hệ thống, client/tenant hoặc bản sao |
| Build/configuration | Phiên bản và change reference |
| Cut-off | Thời điểm chốt dữ liệu |
| Role/person | Người thực hiện và quyền |
| Source key/target key | Khóa nguồn và khóa đích |
| Preconditions | Trạng thái ban đầu và dữ liệu phụ thuộc |
| Steps | Các bước thao tác |
| Expected result | Kết quả và số liệu cụ thể |
| Reconciliation | Báo cáo/chứng từ dùng để đối chiếu |
| Reversibility | Cách reset, reversal hoặc loại khỏi snapshot |
| Status | Pass, Fail, Blocked hoặc Not Run |
| Evidence | Log, document ID, timestamp, report và người xác nhận |

Expected result phải nêu khóa, đối tượng, số lượng, giá trị, trạng thái và phạm vi. Không chỉ ghi “giao dịch thành công”.

## 6. Phân biệt kiểm tra số dư với kiểm tra giao dịch

Kiểm tra số dư xác nhận dữ liệu tại thời điểm chốt. Kiểm tra giao dịch xác nhận người dùng hoặc hệ thống có thể xử lý một hoạt động mới sau khi mở.

Hai loại kiểm tra phải được liên kết nhưng không trộn lẫn:

- Ảnh số dư tại cut-off là baseline và không được thay đổi bởi giao dịch thử.
- Giao dịch thử có thể làm thay đổi số dư trong bản sao kiểm thử.
- Nếu có giao dịch thật sau khi mở, phải có timestamp, reference và quy tắc phân biệt với baseline.
- Giao dịch offline phát sinh trước khi mở hệ thống phải được kiểm soát để nhập đúng một lần sau khi mở.
- Không cộng giao dịch thử hoặc giao dịch sau cut-off vào biên bản số dư lúc chốt.

## 7. Chuẩn bị trước khi chạy smoke test

### 7.1. Chuẩn bị kỹ thuật

- Xác nhận đúng môi trường, client/tenant và build.
- Xác nhận migration/import batch đã kết thúc hoặc có trạng thái rõ.
- Xác nhận database, application service, job scheduler và queue hoạt động.
- Xác nhận interface endpoint và kết nối cần thiết.
- Kiểm tra log lỗi nghiêm trọng và tác vụ đang treo.
- Xác nhận backup/restore point và người chịu trách nhiệm phục hồi.
- Xác nhận monitoring, alert và kênh liên lạc.

### 7.2. Chuẩn bị nghiệp vụ

- Chốt danh sách giao dịch trọng yếu và expected result.
- Xác nhận dữ liệu nguồn và target key.
- Xác nhận role/persona và phạm vi pháp nhân.
- Có danh sách người ký xác nhận theo lĩnh vực.
- Xác định giao dịch nào read-only, giao dịch nào có ghi sổ và cách đảo.
- Xác định giới hạn thời gian và mốc quyết định rollback.
- Thống nhất cách ghi nhận defect và bằng chứng.

### 7.3. Chuẩn bị dữ liệu và khóa

Mỗi đối tượng cần kiểm tra bằng khóa có thể truy nguyên từ nguồn sang đích. Với khoản phải thu/phải trả, đối chiếu partner, invoice/document reference, due date và amount. Với tồn kho, đối chiếu material, plant, storage location, batch/serial, stock type và quantity. Với tài sản, đối chiếu asset ID, nguyên giá, hao mòn và net book value.

Không dùng mô tả hoặc mã rút gọn làm khóa duy nhất nếu có nguy cơ trùng. Giữ mapping table có version, người phê duyệt và log thay đổi.

## 8. Trình tự chạy smoke test

1. **Confirm gate:** trưởng cutover xác nhận môi trường, build, snapshot, backup và cửa sổ kiểm thử.
2. **Access check:** người dùng đúng role đăng nhập và chỉ thấy đúng phạm vi được cấp.
3. **Master lookup:** tra cứu các master và khóa đích quan trọng.
4. **Balance check:** kiểm tra một số dư đại diện theo đối tượng và đối chiếu với baseline.
5. **Critical transaction:** thực hiện một giao dịch đại diện đã được phê duyệt, ưu tiên bản sao có thể đặt lại.
6. **Downstream check:** xác nhận chứng từ, trạng thái, subledger/GL hoặc hệ thống đích liên quan.
7. **Control check:** xác nhận approval, authorization, duplicate guard và audit trail.
8. **Evidence capture:** lưu kết quả, thời điểm, người thực hiện, khóa và báo cáo.
9. **Decision review:** đánh giá Pass/Fail/Blocked và thời gian còn lại.

Nếu một kiểm tra nền tảng thất bại, không tiếp tục các giao dịch phụ thuộc vì có thể tạo thêm dữ liệu sai hoặc làm khó xác định nguyên nhân.

## 9. Smoke test cho phải thu và phải trả

### 9.1. Accounts receivable

Kiểm tra:

- Customer/business partner đúng.
- Invoice/document reference đúng.
- Due date và trạng thái quá hạn đúng.
- Currency và amount đúng.
- Company code/reconciliation account đúng.
- Open item có thể được truy vấn và xử lý theo quyền.

Không chỉ đối chiếu tổng AR. Hai khoản bị gán nhầm khách hàng có thể giữ nguyên tổng số dư nhưng làm sai tuổi nợ, nhắc nợ và thu tiền.

### 9.2. Accounts payable

Kiểm tra:

- Supplier/business partner đúng.
- Invoice reference, due date và amount đúng.
- Payment status và payment block đúng.
- Bank detail được xác minh và có hiệu lực theo policy.
- AP subledger khớp tài khoản đối chiếu GL.

Smoke test không mặc định phải giải phóng payment. Có thể dùng truy vấn, payment proposal ở chế độ mô phỏng hoặc chứng từ test trong bản sao. Chỉ thực hiện payment có ghi sổ khi được phê duyệt, có endpoint giả lập hoặc có quy trình đảo an toàn.

## 10. Smoke test cho tồn kho

Kiểm tra một dòng tồn kho đại diện:

- Material và mô tả đúng.
- Plant, storage location, bin và stock type đúng.
- Batch/serial đúng nếu có.
- Base UOM và quy đổi đúng.
- Quantity khớp nguồn.
- Valuation và currency đúng.
- Người dùng có quyền xem/thực hiện đúng phạm vi.

Nếu có giao dịch thử, xác nhận stock movement và valuation document ở các hệ thống liên quan. Không chỉ kiểm tra số lượng tổng toàn công ty; hàng có thể nằm sai kho hoặc sai stock type mà tổng vẫn khớp.

## 11. Smoke test cho tài sản cố định

Kiểm tra:

- Asset ID và pháp nhân đúng.
- Nguyên giá và ngày đưa vào sử dụng đúng.
- Hao mòn lũy kế đúng.
- Giá trị còn lại được tính đúng.
- Asset class, cost center và account determination đúng.
- Liên kết giữa subledger tài sản và GL đúng.

Giá trị còn lại là thông tin được suy ra từ nguyên giá trừ hao mòn lũy kế. Nếu sổ cái đã có các số dư tài khoản liên quan, không nhập thêm giá trị còn lại như một khoản ghi sổ độc lập nếu điều đó làm tăng trùng số dư.

## 12. Smoke test cho tiền gửi và sổ cái

Kiểm tra:

- Tài khoản ngân hàng và company code đúng.
- Số dư tiền gửi khớp sao kê đã đối chiếu tại cut-off.
- Currency và ngày sao kê đúng.
- Tài khoản đối chiếu ngân hàng khớp GL.
- Trial balance cân và khớp control totals.
- Các số dư đối chiếu không bị nạp hai lần qua cả open items và tài khoản tổng.

Trial balance cân là điều kiện cần, không phải bằng chứng duy nhất về tính đúng đắn. Phải kiểm tra theo từng đối tượng và tài khoản.

## 13. Thứ tự nạp và kiểm tra dữ liệu

Thứ tự phụ thuộc thường gồm:

1. Organizational structure và chart of accounts.
2. Business partner, supplier, customer và material master.
3. Mapping và dữ liệu tham chiếu.
4. Fixed asset master và số dư tài sản.
5. Inventory master và số dư tồn kho.
6. AR/AP open items.
7. Bank/cash và các số dư liên quan.
8. GL opening balances hoặc control accounts theo thiết kế chuyển đổi.
9. Kiểm tra quyền, workflow và báo cáo.

Thứ tự thực tế phải theo phương án migration được duyệt. Điểm quan trọng là không nạp số dư tổng trùng với các khoản mở đã tạo số dư tài khoản đối chiếu. Nếu AR/AP open items đã cập nhật reconciliation account, không nạp lại tổng AR/AP lần nữa vào cùng tài khoản.

## 14. Kiểm tra mapping và lỗi hoán đổi khóa

Mapping đúng phải bảo toàn định danh nghiệp vụ. Các khóa gần giống nhau không được rút gọn theo cách làm mất khả năng phân biệt. Smoke test nên chọn các cặp có nguy cơ va chạm, kiểm tra cả khóa nguồn và khóa đích, rồi đối chiếu thuộc tính của từng đối tượng.

Một lỗi mapping có thể không làm thay đổi record count, tổng số dư hoặc trial balance. Vì vậy, phải kiểm tra:

- Mỗi source key ánh xạ đúng target key.
- Mỗi target key không nhận nhầm đối tượng nguồn.
- Partner, document reference, due date và amount giữ nguyên quan hệ.
- Không có khóa bị mất, trùng hoặc ghép nhầm.
- Bảng mapping có version, owner và audit.

Khi phát hiện sai mapping, giữ nguyên log lượt chạy, đánh dấu dòng sai và sử dụng thủ tục reset/reversal hợp lệ trong môi trường thử. Không nạp chồng dữ liệu mới lên kết quả cũ.

## 15. Rerun, idempotency và bản ghi bị từ chối

Smoke test sau migration cần xác nhận chạy lại cùng đầu vào không tạo thêm bản ghi. Rerun phải có batch/run ID, trạng thái và cách xác định dòng đã được xử lý.

Kiểm tra tối thiểu:

- Chạy cùng đầu vào lần hai không tạo dòng trùng.
- Dòng đã thành công không bị nhân đôi.
- Dòng lỗi có lý do từ chối rõ.
- Sau khi sửa dữ liệu, chỉ dòng được phép tải lại mới được xử lý.
- Thứ tự tải lại tuân theo quan hệ phụ thuộc.
- Tổng record source = loaded + rejected + các trạng thái được giải thích rõ; không bỏ mất dòng trong báo cáo.

Nhánh thử thiếu trường bắt buộc phải chứng minh hệ thống từ chối đúng đối tượng, không âm thầm tạo bản ghi thiếu dữ liệu. Khi bổ sung trường, tải lại theo thủ tục kiểm soát và xác nhận chỉ có một bản ghi đích.

## 16. Đánh giá Pass, Fail và Blocked

| Trạng thái | Ý nghĩa | Hành động |
|---|---|---|
| Pass | Kết quả đúng với expected result, có evidence | Cho phép chuyển sang cổng đánh giá tiếp theo |
| Fail | Có sai khóa, số lượng, tiền, quyền, trạng thái hoặc kết nối | Dừng luồng phụ thuộc, ghi defect và đánh giá sửa/rollback |
| Blocked | Không thể kiểm tra do môi trường, dependency hoặc dữ liệu chưa sẵn sàng | Ghi owner, thời hạn và rủi ro; không tính là Pass |
| Not Run | Chưa thực hiện | Nêu rõ lý do và tác động tới quyết định |

Không được lấy số lượng test Pass để che một test Critical Fail/Blocked. Một khoản phải thu gán nhầm khách hàng là lỗi trọng yếu ngay cả khi tổng AR và trial balance cân.

## 17. Cửa sổ cutover và mốc quyết định rollback

### 17.1. Tính thời gian

Khi có lỗi, cần tính thời gian sửa, chạy lại, kiểm chứng và quay lui. Không chỉ hỏi “còn bao nhiêu phút đến go-live”.

Thời gian cần để tiếp tục:

~~~text
Fix time
+ Rerun time
+ Verification time
+ Contingency
~~~

Thời gian cần để quay lui:

~~~text
Restore time
+ Restore verification
+ Reserve
~~~

Mốc quyết định cuối phải đủ sớm để nếu chọn rollback thì vẫn hoàn thành trong cửa sổ cho phép. Khi ước lượng tiếp tục vượt qua thời điểm có thể quay lui an toàn, phải hoãn/rollback theo governance đã phê duyệt, không chờ đến lúc hết giờ.

### 17.2. Quy tắc quyết định

- Không dùng số liệu chưa được xác minh để ký.
- Không mở hệ thống chỉ vì đã gần hết cửa sổ.
- Không kéo dài cutover nếu làm mất thời gian phục hồi đã dự phòng.
- Nếu dữ liệu trọng yếu sai, ưu tiên bảo toàn tính toàn vẹn và khôi phục.
- Chỉ Go khi dữ liệu, quyền, kết nối, khả năng phục hồi và nhân sự trực đều được xác nhận.

## 18. Quản lý giao dịch offline trong cutover

Đơn hoặc giao dịch phát sinh khi hệ thống đang khóa phải được ghi nhận trong sổ theo dõi offline có kiểm soát:

- Mã giao dịch duy nhất.
- Thời điểm phát sinh.
- Người yêu cầu và người phê duyệt.
- Pháp nhân, khách hàng/nhà cung cấp và nội dung.
- Bằng chứng nguồn.
- Trạng thái đã nhập vào hệ thống nào.
- Người nhập và người kiểm tra.

Sau khi mở giao dịch, chỉ nhập giao dịch vào hệ thống được chọn và đúng một lần. Dùng mã tham chiếu để kiểm tra duplicate. Giao dịch phát sinh sau cut-off không được cộng vào ảnh số dư tại thời điểm chốt; nó thuộc hoạt động sau khi mở và phải được theo dõi riêng.

## 19. Bằng chứng và hồ sơ smoke test

Mỗi lần chạy cần lưu:

- Run ID, environment/copy, build và configuration version.
- Thời điểm cut-off và timestamp thực hiện.
- Source key, target key và mapping version.
- User/persona, role và legal entity.
- Input data và expected result.
- Document ID, status và downstream reference.
- Report đối chiếu trước/sau.
- Log lỗi, rejected row và retry history.
- Người thực hiện, người kiểm tra và quyết định.

Hồ sơ cần phân biệt:

1. Nhật ký kỹ thuật: batch, log, message, job, restore và deployment.
2. Xác nhận nghiệp vụ: số dư, số lượng, đối tác, chứng từ và kiểm soát.
3. Biên bản quyết định dự án: Go/Hold/Rollback/Postpone, lý do và người có thẩm quyền.

Không dùng một ảnh chụp màn hình duy nhất thay cho các loại bằng chứng khác nhau.

## 20. Vai trò và bàn giao

| Vai trò | Trách nhiệm |
|---|---|
| Cutover manager | Điều phối runbook, mốc giờ, dependency và decision log |
| Data migration lead | Batch, mapping, rerun, rejected records và log |
| Finance lead | Ký đối chiếu AR/AP, cash và GL |
| Warehouse lead | Ký số lượng, vị trí, stock type và giá trị tồn |
| Fixed asset owner | Xác nhận nguyên giá, hao mòn và giá trị còn lại |
| IT/Integration lead | Xác nhận kết nối, job, queue, interface và monitoring |
| Operations lead | Xác nhận thời gian, khả năng phục hồi và nhân sự trực |
| Business/process owner | Xác nhận quy trình và khả năng vận hành |
| Steering committee | Quyết định cuối và chấp nhận rủi ro theo thẩm quyền |

Người thực hiện smoke test không nên là người duy nhất xác nhận kết quả của chính mình. Finance, Warehouse và Operations phải ký phần thuộc trách nhiệm; Steering Committee quyết định cuối theo governance dự án.

## 21. Bài thực hành CD-09: Diễn tập chuyển đổi và quyết định vận hành

### 21.1. Phạm vi và dữ liệu đầu vào

Công ty CT09 dùng VND. Giờ Việt Nam. Chốt nguồn lúc 20:00 ngày 30/09/2026. Đích là môi trường thử có thể đặt lại. Các số tiền trong bảng tính bằng triệu đồng. Dùng bộ số này để kiểm tra di chuyển đối tượng khi triển khai mới hoặc đối chiếu trước và sau chuyển đổi hệ thống.

Hai phương án có công cụ và nhật ký riêng; không nạp lại bằng Migration Cockpit vào hệ thống vừa chuyển đổi.

| Khóa nguồn | Khóa đích đúng | Loại | Giá trị (triệu VND) | Dữ kiện kiểm tra |
|---|---|---|---:|---|
| AR-01 | BP-A | Phải thu | 80 | Khách A-09, hạn 25/09, đã quá hạn |
| AR-02 | BP-B | Phải thu | 50 | Khách B-09, hạn 12/10, chưa đến hạn |
| AP-01 | BP-C | Phải trả | 70 | Chưa thanh toán |
| ST-01 | PL1/K01/M01/L01 | Tồn kho | 60 | 100 chiếc × 600.000 đồng |
| FA-01 | TS-01 | Tài sản | 90 | Nguyên giá 120, hao mòn lũy kế 30 |
| BK-01 | NH-01 | Tiền gửi | 40 | Số dư đã đối chiếu sao kê |

### 21.2. Bảng cân đối thử

Bên Nợ gồm:

- Phải thu: 130 triệu.
- Tồn kho: 60 triệu.
- Nguyên giá tài sản: 120 triệu.
- Tiền gửi: 40 triệu.

Tổng bên Nợ: 350 triệu.

Bên Có gồm:

- Hao mòn lũy kế: 30 triệu.
- Phải trả: 70 triệu.
- Vốn: 250 triệu.

Tổng bên Có: 350 triệu.

Giá trị còn lại của tài sản là 90 triệu (120 trừ 30). Dòng tài sản trong bảng nguồn thể hiện giá trị còn lại, không ghi thêm 90 triệu vào sổ cái. Nếu nhập khoản mở đã tạo số dư tài khoản đối chiếu thì không nhập thêm số dư tổng tương ứng.

### 21.3. Lỗi cần tái hiện ở lượt R1

Ở lượt R1, bước chuẩn hóa sai đã rút hai mã khách A-09 và B-09 thành cùng khóa 09. Bảng ánh xạ được sửa tay nhưng ghép nhầm AR-01 sang BP-B và AR-02 sang BP-A.

R1 vẫn có hai khoản phải thu, tổng 130 triệu và sổ cái cân. Tuy nhiên:

- BP-A nhận nhầm AR-02 trị giá 50 triệu thay vì AR-01 trị giá 80 triệu.
- BP-B nhận nhầm AR-01 trị giá 80 triệu thay vì AR-02 trị giá 50 triệu.
- Theo quy ước đích trừ nguồn: BP-A âm 30 triệu; BP-B dương 30 triệu.
- Khoản quá hạn thuộc sai khách hàng.

Không cho phép lệch khóa, số lượng hoặc tiền trên bất kỳ khoản mở nào trong bài thử. Tổng AR và trial balance cân không làm cho R1 trở thành Pass.

### 21.4. Xử lý R1 và chuẩn bị R2

1. Giữ nguyên nhật ký R1 và mã batch/run ID.
2. Đánh dấu hai dòng sai và lưu báo cáo chênh lệch.
3. Sửa bảng ánh xạ AR-01 → BP-A và AR-02 → BP-B.
4. Dùng thủ tục đặt lại hoặc đảo hợp lệ trong môi trường thử.
5. Xác nhận dữ liệu R1 đã được loại khỏi trạng thái đích trước khi nạp lại.
6. Không nạp chồng hai khoản mới lên dữ liệu cũ.
7. Chạy lại cùng đầu vào trong lượt R2.
8. Xác nhận chỉ có đúng một dòng cho mỗi khóa nguồn.

### 21.5. Nhánh thử bản ghi bị từ chối

Trong nhánh thử riêng, bỏ trường bắt buộc của BP-B để kiểm tra:

- Đúng đối tượng bị từ chối.
- Lý do từ chối được ghi rõ.
- Không tạo bản ghi đích thiếu dữ liệu.
- Dòng hợp lệ không bị nhân đôi hoặc mất.
- Sau khi bổ sung trường bắt buộc, tải lại theo đúng thứ tự.
- Đối chiếu theo đối tác, chứng từ, hạn thanh toán và tài khoản trước khi ký.

Nhánh thử này phải có batch/run ID riêng để không trộn với kết quả R2 chuẩn.

### 21.6. Giao dịch thử sau R2

Trong bản sao sau R2, thử thu 20 triệu cho AR-01:

- AR-01 ban đầu 80 triệu, sau thu còn 60 triệu tại BP-A.
- AR-02 vẫn còn 50 triệu tại BP-B.
- Tiền gửi tăng từ 40 lên 60 triệu.
- Tổng phải thu còn 110 triệu.
- Tổng tiền tăng thêm 20 triệu.

Giao dịch thử này dùng để xác nhận khả năng xử lý open item và cash receipt trên bản sao. Loại giao dịch thử khỏi biên bản số dư lúc chốt 20:00.

### 21.7. Đồng hồ diễn tập và quyết định

| Giờ Việt Nam | Mốc và bằng chứng |
|---|---|
| 20:00–20:30 ngày 30/09/2026 | Khóa giao dịch, dừng tác vụ và giao diện, chụp số dư nguồn và xác nhận bản phục hồi |
| 20:30–21:40 | Chuẩn hóa khóa, nạp dữ liệu chủ, số dư và khoản mở theo thứ tự phụ thuộc của phương án thử |
| 21:40–22:10 | Đối chiếu R1, phát hiện hai khóa khách hàng bị hoán đổi |
| 22:10 | Ước lượng sửa và chạy R2 mất 40 phút; kiểm chứng lại mất 20 phút |
| 22:45 | Mốc quyết định cuối để bắt đầu quay lui nếu không còn đủ cửa sổ dự phòng |
| 00:00 ngày 01/10/2026 | Hạn đưa hệ thống đã xác minh trở lại phục vụ |

Nếu tiếp tục theo ước lượng ban đầu từ 22:10, R2 chỉ được xác nhận lúc 23:10. Trong khi đó, quay lui cần 45 phút khôi phục, 15 phút xác minh và 15 phút dự phòng, tổng 75 phút. Vì vậy mốc quyết định cuối là 22:45.

Trưởng vận hành báo không còn đủ cửa sổ dự phòng; chủ nghiệp vụ không ký số liệu R1; Ban chỉ đạo quyết định hoãn và bắt đầu khôi phục trước hoặc tại 22:45. Không chờ tới 23:10. Nếu bắt đầu lúc 22:45, 60 phút khôi phục và xác minh đưa hệ thống tới 23:45, còn 15 phút dự phòng trước hạn 00:00.

### 21.8. Lần diễn tập độc lập tiếp theo và giao dịch offline

Ở lần diễn tập độc lập tiếp theo, R2 đúng khóa và thử giao dịch hoàn tất trước 22:35. Chỉ được phê duyệt khi số dư, phân quyền, kết nối, khả năng phục hồi và nhân sự trực đều được xác nhận.

Đơn ngoại tuyến OFF-09 phát sinh lúc 21:55 phải được nhập đúng một lần trên hệ thống được chọn, sau khi mở giao dịch. Không cộng OFF-09 vào ảnh chốt 20:00. Theo dõi riêng mã đơn, thời điểm, người nhập, người kiểm tra và trạng thái sau khi mở.

### 21.9. Bàn giao và ký xác nhận

- Trưởng tài chính ký đối chiếu công nợ và sổ cái.
- Trưởng kho ký lượng và giá trị.
- Trưởng vận hành xác nhận thời gian cùng khả năng phục hồi.
- Ban chỉ đạo ký quyết định cuối.

Lưu mã lượt chạy, thời điểm, khóa sai và đúng, báo cáo chênh lệch trước và sau, người thực hiện, người kiểm tra và quyết định. Theo dõi đơn OFF-09, tác vụ nền, giao diện và số dư sau khi mở lại.

Phân biệt biên bản quyết định của dự án với nhật ký kỹ thuật và xác nhận nghiệp vụ.

## 22. Checklist và tiêu chí Go/No-Go

### 22.1. Checklist smoke test

- [ ] Đã chốt thời điểm cut-off và lưu ảnh số dư nguồn.
- [ ] Đã xác nhận bản phục hồi và thời gian khôi phục.
- [ ] Build, configuration, environment và batch/run ID rõ ràng.
- [ ] Master data và mapping được kiểm tra theo khóa nguồn/đích.
- [ ] AR/AP được đối chiếu theo partner, document, due date và amount.
- [ ] Inventory được đối chiếu theo material, plant, location, stock type và quantity.
- [ ] Fixed asset được kiểm tra nguyên giá, hao mòn và giá trị còn lại.
- [ ] Cash/bank được đối chiếu sao kê.
- [ ] Trial balance cân và không có số dư bị nạp trùng.
- [ ] Rerun không tạo bản ghi trùng.
- [ ] Bản ghi thiếu trường bắt buộc bị từ chối và có thể tải lại có kiểm soát.
- [ ] Role, company code và quyền truy cập đúng.
- [ ] Interface, job, queue và monitoring hoạt động.
- [ ] Giao dịch thử được phân biệt với ảnh số dư cut-off.
- [ ] Giao dịch offline có mã và được nhập đúng một lần sau khi mở.
- [ ] Finance, Warehouse và Operations đã ký phần trách nhiệm.
- [ ] Steering Committee đã có đủ bằng chứng để quyết định.

### 22.2. Điều kiện Go

Chỉ Go khi:

- Không còn sai lệch khóa, số lượng hoặc tiền trên các đối tượng trọng yếu.
- Các khoản mở gắn đúng đối tác, chứng từ và hạn thanh toán.
- Số dư subledger và GL được đối chiếu.
- Quyền và phạm vi pháp nhân được xác nhận.
- Kết nối, tác vụ nền và giám sát hoạt động.
- Khả năng phục hồi và nhân sự trực đã được xác nhận.
- Các giao dịch thử và giao dịch offline có cách quản lý rõ.
- Người có trách nhiệm ký xác nhận và Ban chỉ đạo quyết định.

### 22.3. Điều kiện Hold/Rollback/Postpone

Hold hoặc Postpone khi:

- Sai mapping làm khoản mở gắn nhầm khách hàng/nhà cung cấp.
- Tổng số dư cân nhưng chi tiết đối tượng không khớp.
- Có bản ghi trùng hoặc thiếu mà chưa xác định được tác động.
- Số dư tài khoản đối chiếu bị nạp hai lần.
- Giao dịch trọng yếu không thể kiểm tra trong cửa sổ cho phép.
- Chưa đủ thời gian quay lui an toàn.
- Finance hoặc owner nghiệp vụ không ký xác nhận.
- Quyền, kết nối, khả năng phục hồi hoặc nhân sự trực chưa sẵn sàng.

Không tiếp tục chỉ để giữ lịch go-live khi dữ liệu trọng yếu chưa được xác minh. Quyết định hoãn cần có lý do, mốc thời gian, phương án khôi phục và điều kiện cho lần diễn tập tiếp theo.

## 23. Mẫu biểu sử dụng trong cutover

### 23.1. Mẫu smoke test record

~~~text
TEST ID / RUN ID:
PROCESS / OBJECT:
SOURCE KEY / TARGET KEY:
ENVIRONMENT / COPY / BUILD:
CUT-OFF TIMESTAMP:
ROLE / PERSON / LEGAL ENTITY:
PRECONDITION:
INPUT DATA:
EXPECTED RESULT:
ACTUAL RESULT:
RECONCILIATION REFERENCE:
STATUS: PASS / FAIL / BLOCKED / NOT RUN
RESET / REVERSAL METHOD:
EVIDENCE:
EXECUTOR / REVIEWER:
~~~

### 23.2. Mẫu quyết định cutover

~~~text
DECISION ID:
DATE / TIME / TIMEZONE:
CURRENT RUN / BUILD:
DATA RECONCILIATION STATUS:
CRITICAL SMOKE TEST STATUS:
OPEN DEFECTS / RISKS:
TIME REMAINING:
ROLLBACK DEADLINE:
RESTORE / VERIFY / RESERVE ESTIMATE:
FINANCE SIGN-OFF:
WAREHOUSE SIGN-OFF:
OPERATIONS SIGN-OFF:
DECISION: GO / HOLD / ROLLBACK / POSTPONE
DECISION OWNER:
RATIONALE / CONDITIONS:
NEXT ACTION / OWNER / DUE TIME:
~~~

## 24. Ghi nhớ

Smoke test bằng giao dịch trọng yếu xác nhận hệ thống sau cutover có thể phục vụ các hoạt động thiết yếu và dữ liệu đích phản ánh đúng đối tượng nghiệp vụ. Tập test cần nhỏ, có mục tiêu, dựa trên rủi ro và đủ bằng chứng. Tổng số dư hoặc trial balance cân không thể thay thế kiểm tra khóa, đối tác, chứng từ, hạn thanh toán, số lượng và giá trị.

Giữ nhật ký từng lượt chạy, phân biệt ảnh số dư cut-off với giao dịch thử và giao dịch offline, kiểm soát rerun để không nạp trùng. Khi phát hiện sai lệch trọng yếu, tính cả thời gian sửa, chạy lại, kiểm chứng và quay lui. Quyết định Go chỉ được đưa ra khi dữ liệu, quyền, kết nối, phục hồi, nhân sự trực và xác nhận nghiệp vụ đều đạt. Trong diễn tập CD-09, R1 sai mapping dù tổng AR 130 triệu và bảng cân đối 350 triệu vẫn cân; quyết định đúng là hoãn trước hoặc tại 22:45 thay vì chờ kết quả R2 dự kiến 23:10. Đây là nguyên tắc bảo vệ tính toàn vẹn dữ liệu và cửa sổ vận hành trong mọi đợt chuyển đổi ERP.
