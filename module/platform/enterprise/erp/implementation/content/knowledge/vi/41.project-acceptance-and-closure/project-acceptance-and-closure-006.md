# Rủi ro hoặc ngoại lệ được ghi rõ thay vì bỏ qua ngầm

## 1. Mục tiêu: nghiệm thu minh bạch và đóng dự án có trách nhiệm

Ở giai đoạn nghiệm thu và đóng dự án ERP, nhóm triển khai thường chịu áp lực hoàn tất danh sách công việc, giải ngân, bàn giao và giải phóng nhân sự. Trong lúc đó, vẫn có thể còn rủi ro chưa được xử lý triệt để, lỗi còn mở, chênh lệch dữ liệu, quy trình chưa đạt, tài liệu chưa hoàn tất hoặc điều kiện vận hành chưa được xác nhận. Nếu các mục này bị bỏ qua trong biên bản nghiệm thu, tổ chức sẽ mất khả năng biết điều gì đã được chấp nhận, ai chịu trách nhiệm và cần làm gì tiếp theo.

Ghi rõ rủi ro hoặc ngoại lệ nghĩa là mọi điểm chưa đạt, chưa chắc chắn hoặc được phép khác tiêu chí chuẩn phải được nhận diện, phân loại, đánh giá, gán owner, có hành động hoặc quyết định chấp nhận, có thời hạn và được lưu cùng bằng chứng. Nghiệm thu không yêu cầu dự án phải không còn bất kỳ rủi ro nào; nó yêu cầu các rủi ro và ngoại lệ còn lại phải được hiểu và quyết định bởi đúng cấp có thẩm quyền.

Trong module **ERP_IMPLEMENTATION**, nguyên tắc này kết nối quản lý rủi ro dự án, chất lượng dữ liệu, kiểm thử, chuyển đổi, bảo mật, bàn giao vận hành và governance. Một hệ thống có thể đã hoạt động nhưng vẫn chưa đủ điều kiện đóng dự án nếu các sai lệch trọng yếu chưa được xử lý hoặc chưa được chấp nhận minh bạch.

Sau bài học, người học có thể:

1. Phân biệt risk, issue, defect, assumption, dependency, change request và exception/waiver.
2. Xây dựng risk register và exception register phục vụ nghiệm thu.
3. Đánh giá likelihood, impact, proximity, velocity và residual risk.
4. Chọn cách ứng phó, owner, action, trigger và hạn xử lý.
5. Xác định tiêu chí nghiệm thu và bằng chứng cho từng phạm vi ERP.
6. Phân biệt nghiệm thu đầy đủ, nghiệm thu có điều kiện và chưa đủ điều kiện nghiệm thu.
7. Lập decision log và phê duyệt chấp nhận rủi ro/ngoại lệ đúng thẩm quyền.
8. Chuyển giao rủi ro tồn dư, open issue và nghĩa vụ theo dõi sang vận hành.

Đầu ra cần có là risk register, issue/defect log, exception/waiver register, acceptance criteria matrix, evidence pack, decision log, residual risk handover và project closure report.

## 2. Phân biệt các khái niệm để ghi nhận đúng

Các mục sau không thể thay thế cho nhau. Phân loại sai khiến đội dự án chọn sai hành động hoặc báo cáo sai trạng thái.

| Khái niệm | Ý nghĩa | Ví dụ ERP | Cách quản lý |
|---|---|---|---|
| Risk | Sự kiện chưa chắc chắn có thể ảnh hưởng mục tiêu trong tương lai | Interface ngân hàng có thể không hoàn tất đối soát cuối ngày | Đánh giá, ứng phó, theo dõi trigger |
| Issue | Vấn đề đã xảy ra và đang cần xử lý | Batch thanh toán hiện bị treo | Gán owner, action và hạn giải quyết |
| Defect | Sản phẩm/cấu hình không đáp ứng yêu cầu đã xác định | Workflow bỏ qua bước phê duyệt hạn mức | Sửa, kiểm thử lại, xác nhận đóng |
| Assumption | Điều được coi là đúng để lập kế hoạch nhưng chưa được xác minh đầy đủ | Nhà cung cấp sẽ hỗ trợ test EDI trước cutover | Xác minh, đặt hạn và đánh giá nếu giả định sai |
| Dependency | Điều kiện hoặc đầu ra từ nhóm/hệ thống khác cần có để tiếp tục | Data conversion phụ thuộc mã vendor đã được chuẩn hóa | Theo dõi owner, ngày cần và phương án dự phòng |
| Change request | Yêu cầu thay đổi baseline/phạm vi/thiết kế đã duyệt | Bổ sung thêm một pháp nhân vào go-live | Đánh giá tác động, phê duyệt change control |
| Exception | Trường hợp không đáp ứng đầy đủ tiêu chí hoặc quy trình chuẩn nhưng được đề nghị xử lý theo ngoại lệ | Một báo cáo phụ chưa hoàn tất tại ngày nghiệm thu | Ghi phạm vi, lý do, kiểm soát bù và quyết định |
| Waiver | Quyết định có thẩm quyền miễn/giảm một yêu cầu cụ thể trong phạm vi xác định | Chấp nhận tạm một báo cáo không trọng yếu chưa tự động hóa | Phê duyệt rõ, giới hạn và thời hạn |

### 2.1. Risk và issue

Risk mô tả điều có thể xảy ra; issue mô tả điều đã xảy ra. Khi risk xảy ra, cập nhật thành issue và ghi lại diễn biến. Không giữ một rủi ro ở trạng thái theo dõi khi sự kiện đã xảy ra nhằm làm đẹp báo cáo.

### 2.2. Issue và defect

Issue là khái niệm rộng. Defect là một loại vấn đề liên quan đến việc sản phẩm, cấu hình hoặc kết quả không đáp ứng yêu cầu. Một issue có thể là defect, thiếu nguồn lực, quyết định chưa có hoặc sự cố từ nhà cung cấp.

### 2.3. Exception và waiver

Exception ghi nhận sự khác biệt so với tiêu chí hoặc quy trình. Waiver là quyết định cho phép miễn một yêu cầu cụ thể. Có exception không đồng nghĩa đã được waiver. Nếu không có phê duyệt waiver hợp lệ, tiêu chí vẫn chưa đạt và mục đó phải tiếp tục mở.

### 2.4. Assumption và dependency

Assumption là điều nhóm dự án tạm coi là đúng; dependency là điều kiện phụ thuộc vào một bên, hệ thống hoặc đầu ra khác. Khi assumption được xác minh, ghi bằng chứng và đóng; nếu sai, chuyển thành risk/issue và đánh giá lại kế hoạch.

## 3. Nguyên tắc ghi nhận và quản trị minh bạch

### 3.1. Không có ngầm chấp nhận

Không được xem một mục là đã chấp nhận chỉ vì:

- Không ai nhắc lại trong cuộc họp.
- Đã quá ngày dự kiến hoàn thành.
- Người dùng đã bắt đầu sử dụng hệ thống.
- Biên bản nghiệm thu đã có chữ ký tổng thể.
- Vendor nói đây là hành vi bình thường.
- Nhóm dự án chuyển mục đó sang phụ lục mà không có owner hoặc quyết định.

Sự im lặng không phải phê duyệt. Việc vận hành tiếp tục không tự động xóa nghĩa vụ xử lý defect, rủi ro hoặc ngoại lệ.

### 3.2. Ghi sự thật và mức độ chắc chắn

Mỗi mục cần phân biệt:

- Sự kiện đã được xác minh.
- Nhận định/giả thuyết.
- Dữ liệu còn thiếu.
- Giả định đang dùng.
- Quyết định đã được phê duyệt.

Không ghi dự báo như sự thật. Ví dụ, nhà cung cấp sẽ hoàn tất interface vào thứ Sáu phải được ghi là forecast/assumption cho đến khi có xác nhận và bằng chứng test.

### 3.3. Mô tả cụ thể, tránh ngôn ngữ mơ hồ

Tránh các câu như “còn một vài lỗi nhỏ”, “cần theo dõi thêm”, “đã thống nhất xử lý sau” hoặc “không ảnh hưởng đáng kể” nếu không có phạm vi và bằng chứng. Hãy ghi module, quy trình, legal entity, site, số lượng bản ghi, giá trị ảnh hưởng, tiêu chí chưa đạt và người ra quyết định.

### 3.4. Ghi cả tác động tích cực và bất lợi

Một ngoại lệ có thể giúp go-live đúng lịch nhưng làm tăng công việc thủ công, rủi ro đối soát hoặc phụ thuộc cá nhân. Biên bản cần ghi cả lợi ích, chi phí, kiểm soát bù và tác động còn lại.

### 3.5. Tách trạng thái kỹ thuật và quyết định quản trị

Defect có thể ở trạng thái Fixed nhưng chưa Verified. Một risk có thể được Mitigated nhưng residual risk vẫn còn. Một exception có thể đã được Approved nhưng action bù chưa hoàn tất. Không gộp các trạng thái này thành một nhãn Done.

## 4. Vòng đời quản lý rủi ro và ngoại lệ

~~~mermaid
flowchart TD
    A["Nhận diện risk / issue / defect / exception"] --> B["Phân loại và ghi register"]
    B --> C["Đánh giá impact, likelihood, proximity"]
    C --> D["Chọn response và kiểm soát"]
    D --> E["Gán owner, action, trigger, due date"]
    E --> F["Theo dõi và thu thập evidence"]
    F --> G{"Đã đạt tiêu chí?"}
    G -->|Có| H["Xác minh và đóng mục"]
    G -->|Chưa| I{"Có đề nghị chấp nhận ngoại lệ?"}
    I -->|Không| J["Tiếp tục xử lý / escalate"]
    I -->|Có| K["Thẩm định và phê duyệt đúng thẩm quyền"]
    K --> L["Ghi residual risk, điều kiện và hạn"]
    L --> M["Bàn giao owner theo dõi"]
    J --> C
~~~

Mỗi mục phải có lịch sử cập nhật. Không ghi đè nội dung ban đầu khi thay đổi đánh giá; giữ lại ngày, người cập nhật và lý do.

## 5. Risk register: cấu trúc và trường thông tin

### 5.1. Trường tối thiểu

| Trường | Mục đích |
|---|---|
| Risk ID | Định danh duy nhất |
| Title/statement | Mô tả sự kiện, nguyên nhân và hậu quả |
| Category | Dữ liệu, tích hợp, bảo mật, vận hành, tài chính… |
| Cause | Nguyên nhân hoặc điều kiện tạo rủi ro |
| Event | Sự kiện không chắc chắn có thể xảy ra |
| Consequence | Tác động tới mục tiêu |
| Likelihood | Khả năng xảy ra |
| Impact | Mức độ ảnh hưởng |
| Proximity/velocity | Thời điểm gần và tốc độ tác động |
| Inherent risk | Mức rủi ro trước kiểm soát |
| Controls/response | Kiểm soát và phương án ứng phó |
| Residual risk | Mức rủi ro còn lại |
| Risk owner | Người chịu trách nhiệm quản lý rủi ro |
| Action owner | Người thực hiện hành động cụ thể |
| Trigger/indicator | Dấu hiệu cần kích hoạt response |
| Due date/review date | Hạn hành động và ngày xem xét |
| Status | Open, monitoring, mitigated, escalated, closed |
| Evidence/decision | Bằng chứng và quyết định liên quan |

### 5.2. Cách viết risk statement

Sử dụng cấu trúc:

**Do [nguyên nhân/điều kiện], có thể xảy ra [sự kiện], dẫn đến [hậu quả đối với mục tiêu].**

Ví dụ:

“Do một số vendor chưa hoàn tất xác minh bank details trước ngày chuyển đổi, có thể phát sinh payment bị hold hoặc chuyển sai tài khoản, dẫn đến chậm thanh toán và gián đoạn quan hệ nhà cung cấp.”

Cấu trúc này giúp tách nguyên nhân, sự kiện và hậu quả để chọn response phù hợp.

### 5.3. Risk owner và action owner

Risk owner chịu trách nhiệm theo dõi toàn bộ rủi ro và bảo đảm có quyết định phù hợp. Action owner chịu trách nhiệm thực hiện một hành động cụ thể. Hai vai trò có thể là hai người khác nhau. Giao action không làm mất trách nhiệm của risk owner.

### 5.4. Trạng thái risk

- Open: đã ghi nhận, chưa có response hoàn tất.
- Assessing: đang đánh giá.
- Treating: đang thực hiện hành động.
- Monitoring: kiểm soát đã thiết lập, tiếp tục theo dõi.
- Escalated: vượt khẩu vị hoặc thẩm quyền của owner.
- Closed: nguyên nhân/điều kiện đã được loại bỏ hoặc rủi ro không còn áp dụng, có bằng chứng.

Không đóng risk chỉ vì dự án đã kết thúc. Nếu rủi ro còn tồn tại sau chuyển giao, đổi owner và chuyển sang risk register vận hành.

## 6. Đánh giá mức độ rủi ro

### 6.1. Likelihood

Có thể dùng thang định tính 1–5:

| Điểm | Mô tả tham khảo |
|---:|---|
| 1 | Hiếm: ít có khả năng xảy ra trong điều kiện hiện tại |
| 2 | Không thường xuyên: có thể xảy ra nhưng chưa có dấu hiệu gần |
| 3 | Có thể: có tiền lệ hoặc điều kiện khiến sự kiện có khả năng xảy ra |
| 4 | Nhiều khả năng: đã có dấu hiệu hoặc thường xảy ra |
| 5 | Gần như chắc chắn: đang diễn ra hoặc có xác suất rất cao |

Nếu sự kiện đã xảy ra, chuyển thành issue thay vì tiếp tục chấm likelihood như một risk thuần túy.

### 6.2. Impact

Đánh giá theo nhiều chiều:

- Tài chính: số tiền, thanh toán, doanh thu, chi phí, thuế và kỳ kế toán.
- Nghiệp vụ: khả năng mua, bán, sản xuất, giao hàng và đóng sổ.
- Dữ liệu: mất, sai, trùng, thiếu hoặc không truy vết được.
- Bảo mật: truy cập trái phép, lộ dữ liệu hoặc vi phạm SoD.
- Tuân thủ: nghĩa vụ pháp lý, thuế, kiểm toán, hợp đồng.
- Dịch vụ: số người dùng, site, pháp nhân và thời gian gián đoạn.
- Danh tiếng: ảnh hưởng khách hàng, nhà cung cấp và đối tác.

Không chỉ dùng giá trị tiền để xếp mức độ. Một lỗi quyền admin hoặc sai dữ liệu thuế có thể nghiêm trọng dù số dòng ít.

### 6.3. Proximity và velocity

- Proximity cho biết rủi ro có thể xảy ra khi nào: trong cutover, kỳ close kế tiếp, mùa cao điểm hoặc khi certificate hết hạn.
- Velocity cho biết hậu quả lan nhanh đến đâu sau khi sự kiện xảy ra.

Một rủi ro có likelihood vừa phải nhưng có thể lan rộng trong vài phút qua interface có thể cần ưu tiên cao.

### 6.4. Ma trận điểm

Có thể tính:

\[
\text{Inherent score} = \text{Likelihood} \times \text{Impact}
\]

Với thang 1–5, điểm nằm trong khoảng 1–25. Ví dụ:

| Điểm | Mức tham khảo |
|---:|---|
| 1–4 | Thấp |
| 5–9 | Trung bình |
| 10–16 | Cao |
| 17–25 | Rất cao |

Đây là ngưỡng minh họa; tổ chức phải phê duyệt tiêu chí và điều chỉnh theo khẩu vị rủi ro. Nếu có tác động nghiêm trọng về bảo mật, pháp lý hoặc an toàn, không để điểm nhân đơn giản làm giảm mức ưu tiên.

### 6.5. Inherent và residual risk

- Inherent risk là mức rủi ro trước khi xét kiểm soát.
- Residual risk là mức còn lại sau khi các kiểm soát/response đã được thực hiện hoặc xác nhận.

Không giảm residual score chỉ vì action đã được lên kế hoạch. Chỉ đánh giá lại khi có bằng chứng kiểm soát thực sự hoạt động.

### 6.6. Ví dụ tính điểm

Rủi ro interface payment: likelihood 4, impact 5. Inherent score = 20, mức rất cao theo ngưỡng minh họa. Dự án bổ sung idempotency, đối soát bank statement và cảnh báo queue. Sau kiểm thử, likelihood còn 2, impact vẫn 5; residual score = 10, vẫn ở mức cao. Rủi ro chưa thể đóng; cần owner vận hành tiếp tục theo dõi và có phương án xử lý khi alert kích hoạt.

## 7. Chọn phương án ứng phó rủi ro

### 7.1. Avoid – tránh rủi ro

Thay đổi kế hoạch hoặc phạm vi để loại bỏ nguyên nhân tạo rủi ro. Ví dụ: chưa đưa một interface chưa được kiểm thử vào phạm vi go-live; chuyển sang phương thức vận hành đã được kiểm chứng trong thời gian ngắn.

Avoid có thể ảnh hưởng tiến độ hoặc lợi ích dự án. Phải ghi rõ trade-off và người phê duyệt thay đổi.

### 7.2. Mitigate – giảm thiểu

Giảm likelihood hoặc impact bằng kiểm soát. Ví dụ:

- Reconcile master data theo từng partner trước load.
- Thêm validation khóa và duplicate detection.
- Diễn tập restore trước cutover.
- Bổ sung monitoring cho queue/interface.
- Tách role tạo và duyệt payment.

Ghi rõ kiểm soát nào làm giảm likelihood, kiểm soát nào hạn chế impact và bằng chứng kiểm tra.

### 7.3. Transfer/share – chuyển giao hoặc chia sẻ

Chuyển một phần trách nhiệm/tác động theo hợp đồng, bảo hiểm hoặc thỏa thuận với nhà cung cấp. Chuyển giao không làm tổ chức hết trách nhiệm quản lý rủi ro. Ví dụ, vendor chịu trách nhiệm khắc phục defect theo SLA nhưng doanh nghiệp vẫn phải kiểm tra fix, kiểm soát dữ liệu và quyết định go/no-go.

### 7.4. Accept – chấp nhận

Chấp nhận khi tổ chức hiểu rủi ro tồn dư và người có thẩm quyền đồng ý chịu trách nhiệm. Chấp nhận phải nêu:

- Lý do không xử lý thêm trước nghiệm thu.
- Tác động có thể xảy ra.
- Phạm vi người dùng/quy trình/pháp nhân.
- Kiểm soát bù và contingency.
- Owner sau đóng dự án.
- Hạn xem xét lại hoặc ngày hết hiệu lực.
- Authority phê duyệt.

Chấp nhận rủi ro không đồng nghĩa miễn trách nhiệm pháp lý hoặc bỏ qua kiểm soát bắt buộc.

### 7.5. Contingency và trigger

Response cần mô tả hành động khi risk xảy ra. Ví dụ, nếu interface ngân hàng không nhận acknowledgement trong ngưỡng được duyệt, dừng retry tự động, kiểm tra trạng thái giao dịch ở ngân hàng, chuyển sang quy trình xác minh và thông báo Treasury.

Trigger phải đo được hoặc nhận diện được. Tránh ghi “nếu có vấn đề thì báo quản lý”.

## 8. Exception register và waiver

### 8.1. Khi nào cần ghi exception?

Ghi exception khi:

- Một acceptance criterion chưa đạt nhưng dự án đề nghị nghiệm thu có điều kiện.
- Một quy trình đang dùng workaround thay cho quy trình đích.
- Một báo cáo, interface, tài liệu hoặc chức năng chưa hoàn tất.
- Một nhóm/site/pháp nhân chưa đáp ứng readiness như phạm vi cam kết.
- Có chênh lệch dữ liệu được đề nghị chấp nhận tạm.
- Một yêu cầu chuẩn bị miễn/giảm theo quyết định có thẩm quyền.

### 8.2. Trường thông tin exception

| Trường | Nội dung |
|---|---|
| Exception ID | Mã duy nhất |
| Criterion/reference | Tiêu chí, hợp đồng hoặc yêu cầu bị ngoại lệ |
| Description | Điều chưa đạt và phạm vi |
| Reason | Nguyên nhân và lý do đề nghị |
| Evidence | Kết quả test, report, log hoặc tài liệu |
| Impact | Ảnh hưởng tới nghiệp vụ, tài chính, dữ liệu, bảo mật |
| Compensating control | Kiểm soát bù |
| Owner | Người chịu trách nhiệm xử lý/theo dõi |
| Approver | Người có thẩm quyền chấp nhận |
| Expiry/review date | Hạn hiệu lực và ngày xem xét |
| Exit criteria | Điều kiện để đóng ngoại lệ |
| Status | Proposed, approved, rejected, expired, closed |

### 8.3. Waiver phải cụ thể

Một waiver hợp lệ cần chỉ rõ:

- Yêu cầu nào được miễn hoặc giảm.
- Phạm vi áp dụng và phạm vi không áp dụng.
- Thời hạn hiệu lực.
- Lý do và tác động.
- Kiểm soát bù.
- Người phê duyệt theo authority matrix.
- Điều kiện hết hiệu lực hoặc thu hồi.

Không dùng waiver chung chung kiểu “chấp nhận toàn bộ open items còn lại”. Mỗi mục phải được liệt kê hoặc tham chiếu rõ tới danh sách có version.

### 8.4. Không waiver nghĩa vụ bắt buộc

Không được tự ý miễn yêu cầu pháp lý, thuế, bảo mật, kiểm soát nội bộ hoặc hợp đồng nếu người phê duyệt không có thẩm quyền. Nếu không thể đáp ứng nghĩa vụ bắt buộc, phải escalate để tìm phương án tuân thủ hoặc dừng nghiệm thu/phạm vi bị ảnh hưởng.

### 8.5. Ngoại lệ có thời hạn

Mọi exception được chấp nhận tạm thời phải có expiry/review date. Trước ngày hết hạn, owner phải:

1. Cung cấp bằng chứng đã khắc phục.
2. Đề nghị gia hạn với impact assessment mới.
3. Hoặc kích hoạt phương án thay thế/dừng phạm vi.

Không để exception hết hạn nhưng vẫn được xem là hợp lệ do không ai theo dõi.

## 9. Quản lý issue và defect còn mở tại nghiệm thu

### 9.1. Issue log

Issue log ghi vấn đề đã xảy ra, ảnh hưởng hiện tại, owner, action và hạn xử lý. Tại thời điểm nghiệm thu, mỗi issue cần được phân loại:

- Đã xử lý và verified.
- Đang xử lý nhưng không ảnh hưởng tiêu chí trọng yếu.
- Có workaround đã được phê duyệt.
- Chưa xử lý và có thể ngăn nghiệm thu.
- Chuyển sang operations với owner và SLA rõ.

### 9.2. Defect severity

Doanh nghiệp có thể dùng severity theo ảnh hưởng:

- Critical: dữ liệu/số dư sai trọng yếu, vi phạm bảo mật, giao dịch cốt lõi không thể thực hiện hoặc có nguy cơ mất dữ liệu.
- High: quy trình quan trọng bị gián đoạn, workaround không bền vững hoặc ảnh hưởng nhiều nhóm.
- Medium: chức năng bị hạn chế nhưng có workaround kiểm soát.
- Low: lỗi giao diện/tài liệu hoặc ảnh hưởng nhỏ không cản trở nghiệp vụ.

Severity phải gắn với tiêu chí đã duyệt. Không hạ severity chỉ để đạt điều kiện đóng dự án.

### 9.3. Defect fixed chưa chắc đã closed

Một defect chỉ đóng sau khi:

- Fix được triển khai đúng version/environment.
- Retest đạt.
- Regression test các luồng liên quan đạt.
- Không tạo side effect mới.
- Evidence được lưu.
- Người có trách nhiệm xác nhận.

Nếu vendor nói đã fix nhưng chưa có test evidence, trạng thái vẫn là pending verification.

### 9.4. Workaround

Workaround cần mô tả:

- Bước thực hiện và người có quyền.
- Điều kiện được sử dụng.
- Rủi ro và giới hạn.
- Cách kiểm tra đầu ra.
- Thời hạn áp dụng.
- Trigger dừng workaround.
- Kế hoạch permanent fix.

Không chấp nhận workaround làm mất audit trail, phá vỡ SoD hoặc tạo giao dịch ngoài hệ thống mà không có đối soát.

## 10. Gắn rủi ro và ngoại lệ với acceptance criteria

### 10.1. Acceptance criteria phải đo được

Mỗi tiêu chí cần:

- Phạm vi và đối tượng áp dụng.
- Điều kiện pass/fail.
- Ngưỡng/tolerance đã được phê duyệt.
- Phương pháp kiểm tra.
- Evidence cần lưu.
- Người xác nhận.

Ví dụ, tiêu chí “dữ liệu phải chính xác” chưa đủ. Cần nêu domain, cutoff, số lượng record, control totals, đối chiếu khóa, ngưỡng sai lệch và người ký.

### 10.2. Traceability

Liên kết:

Requirement → Design → Configuration/Build → Test case → Test result → Defect/Exception → Acceptance decision.

Nếu một yêu cầu chưa được kiểm thử, ghi rõ là thiếu evidence hoặc exception; không đánh dấu pass theo suy đoán.

### 10.3. Acceptance matrix

| Workstream | Tiêu chí tham khảo | Bằng chứng | Người xác nhận |
|---|---|---|---|
| Data migration | Record count, khóa, quantity/amount và trạng thái khớp | Migration/reconciliation report | Data owner |
| Finance | AR/AP, subledger và GL đối chiếu | Signed reconciliation | Finance Controller |
| Inventory | Tồn theo item/location/lot/status khớp | Stock reconciliation | Warehouse owner |
| Integration | Message, retry, duplicate và downstream result đạt | Interface test/log | Integration owner |
| Security | Role, SoD, privileged access đúng | Access review/SoD report | Security owner |
| UAT | Scenario trọng yếu đạt, defect theo ngưỡng | UAT evidence/sign-off | Business owner |
| Performance | Throughput/response time theo workload được duyệt | Performance report | Technical owner |
| Operations | Runbook, monitoring, backup, support roster sẵn sàng | Handover evidence | Operations manager |
| Compliance | Nghĩa vụ thuế, pháp lý, audit được đáp ứng | Review/approval evidence | Compliance/Finance |

### 10.4. Critical criteria

Tiêu chí critical phải được định nghĩa trước nghiệm thu. Ví dụ:

- Không có sai lệch chưa giải thích ở số dư trọng yếu.
- Không có lỗi nghiêm trọng về quyền hoặc dữ liệu nhạy cảm.
- Quy trình thanh toán/ghi nhận tài chính cốt lõi hoạt động.
- Có khả năng phục hồi đã được kiểm chứng.
- Các interface trọng yếu không tạo duplicate hoặc mất giao dịch.

Không dùng điểm trung bình của nhiều workstream để che một tiêu chí critical chưa đạt.

## 11. Quyết định nghiệm thu: pass, conditional acceptance hay no-go

### 11.1. Nghiệm thu đầy đủ

Có thể nghiệm thu đầy đủ khi:

- Tiêu chí bắt buộc đạt và có bằng chứng.
- Defect trọng yếu đã được xử lý, retest và verified.
- Dữ liệu, quyền, tích hợp và vận hành đáp ứng phạm vi.
- Rủi ro tồn dư nằm trong khẩu vị và đã được owner phù hợp chấp nhận.
- Hồ sơ bàn giao và trách nhiệm vận hành đã rõ.

### 11.2. Nghiệm thu có điều kiện

Có thể xem xét conditional acceptance khi tổ chức cho phép và ngoại lệ:

- Không vi phạm nghĩa vụ bắt buộc hoặc tiêu chí critical.
- Có phạm vi giới hạn, tác động được đánh giá.
- Có kiểm soát bù hoạt động được.
- Có owner, due date, expiry/review date và exit criteria.
- Được phê duyệt bởi đúng cấp.
- Có kế hoạch và nguồn lực hoàn tất sau nghiệm thu.

Conditional acceptance không phải cách đổi tên một defect nghiêm trọng thành “việc sau go-live”. Phải nêu rõ điều kiện nào chưa đạt và quyền sử dụng/phạm vi nào bị giới hạn.

### 11.3. No-go hoặc hoãn nghiệm thu

Hoãn hoặc từ chối nghiệm thu khi:

- Có sai lệch dữ liệu trọng yếu chưa giải thích.
- Có lỗi bảo mật/SoD hoặc truy cập trái phép chưa kiểm soát.
- Quy trình tài chính hoặc nghiệp vụ cốt lõi không hoạt động.
- Không có bằng chứng backup/recovery cần thiết.
- Interface trọng yếu có nguy cơ mất hoặc duplicate giao dịch.
- Không có người nhận vận hành hoặc không có khả năng hỗ trợ.
- Ngoại lệ chưa có approver đúng thẩm quyền.

### 11.4. Không dùng một điểm tổng duy nhất

Điểm readiness tổng hợp có thể hỗ trợ báo cáo nhưng không thay thế tiêu chí critical. Một workstream màu xanh không bù cho một workstream có lỗi nghiêm trọng. Decision maker phải nhìn thấy từng mục còn mở và tác động của chúng.

## 12. Chấp nhận rủi ro tồn dư và phê duyệt ngoại lệ

### 12.1. Người có thẩm quyền chấp nhận

Người quản lý rủi ro có thể không phải người có quyền chấp nhận rủi ro. Authority phụ thuộc mức tác động và policy:

- Process owner có thể chấp nhận workaround trong phạm vi quy trình được giao.
- Finance Controller/authorized finance approver quyết định ngoại lệ tài chính theo thẩm quyền.
- Security owner/CISO hoặc cấp được ủy quyền xem xét rủi ro truy cập/bảo mật.
- Sponsor/Steering Committee quyết định các rủi ro ảnh hưởng mục tiêu, phạm vi hoặc lợi ích dự án.
- Legal/Compliance tham gia khi liên quan nghĩa vụ pháp lý, thuế, hợp đồng hoặc tuân thủ.

Không giả định sponsor có thể miễn mọi nghĩa vụ. Một số yêu cầu chỉ người có thẩm quyền chuyên môn hoặc pháp lý mới có thể quyết định.

### 12.2. Nội dung decision record

Ghi tối thiểu:

- Decision ID và ngày giờ.
- Risk/Exception ID liên quan.
- Các lựa chọn đã xem xét.
- Tác động và residual risk.
- Kiểm soát bù và contingency.
- Phạm vi chấp nhận.
- Người đề xuất, người tham vấn và người phê duyệt.
- Thời hạn, ngày review và điều kiện thu hồi.
- Điều kiện để chuyển sang trạng thái khác.

### 12.3. Không chấp nhận bằng chữ ký chung

Một chữ ký ở cuối biên bản tổng thể không đủ nếu không thể xác định người ký đã chấp nhận ngoại lệ nào. Danh sách ngoại lệ phải được đính kèm hoặc tham chiếu bằng ID, version và số lượng trang/tệp. Người ký phải xác nhận đúng vai trò và thẩm quyền.

### 12.4. Gia hạn ngoại lệ

Gia hạn cần đánh giá lại:

- Điều kiện ban đầu còn đúng không?
- Có incident/near miss mới không?
- Kiểm soát bù có hoạt động không?
- Residual risk thay đổi thế nào?
- Có giải pháp permanent fix không?
- Ai phê duyệt thời hạn mới?

Không tự động gia hạn vì action chưa hoàn thành.

## 13. Decision log và bằng chứng nghiệm thu

### 13.1. Decision log

Decision log ghi quyết định quản trị, bao gồm cả quyết định chấp nhận, từ chối, hoãn, giảm phạm vi, mở rộng phạm vi và chuyển giao. Mỗi quyết định cần có bối cảnh, lựa chọn, lý do, người phê duyệt và tác động.

### 13.2. Evidence pack

Evidence pack nên liên kết:

- Acceptance criteria và requirement ID.
- Test case/result và defect liên quan.
- Risk/exception/waiver ID.
- Approval và decision record.
- Report, reconciliation và audit log.
- Version hệ thống/configuration.
- Người thực hiện, reviewer và timestamp.

### 13.3. Tính toàn vẹn của bằng chứng

Giữ bản gốc và version. Không sửa report sau khi ký mà không tạo phiên bản mới và ghi lý do. Bằng chứng phải xác định nguồn, thời điểm, phạm vi và người xác nhận. Screenshot đơn lẻ không thay thế report hoặc log khi cần chứng minh số liệu.

### 13.4. Lưu trữ và truy cập

Lưu hồ sơ theo policy lưu trữ dự án, tài chính, hợp đồng và kiểm toán. Giới hạn quyền truy cập, bảo vệ dữ liệu nhạy cảm và bảo đảm người nhận vận hành có thể truy cập runbook/evidence cần thiết.

## 14. RACI và trách nhiệm trong giai đoạn nghiệm thu

### 14.1. Vai trò chính

| Vai trò | Trách nhiệm |
|---|---|
| Project Manager | Điều phối acceptance, register, decision log và closure |
| Sponsor | Bảo đảm mục tiêu, nguồn lực và quyết định thuộc thẩm quyền |
| Steering Committee | Quyết định go/no-go, conditional acceptance và rủi ro vượt thẩm quyền |
| Process Owner | Xác nhận quy trình, workaround và tác động nghiệp vụ |
| Data Owner | Xác nhận dữ liệu, chất lượng và chênh lệch |
| Finance Controller | Xác nhận số dư, subledger/GL và ngoại lệ tài chính |
| Security/Compliance | Đánh giá quyền, SoD, dữ liệu nhạy cảm và nghĩa vụ tuân thủ |
| Technical/Integration Owner | Xác nhận nền tảng, interface, monitoring và recovery |
| Operations Manager | Nhận residual risk, open item, runbook và nghĩa vụ theo dõi |
| Vendor/Partner Manager | Theo dõi nghĩa vụ nhà cung cấp, warranty và open case |

### 14.2. RACI tham khảo

| Hoạt động | PM | Process/Data owner | Risk owner | Approver | Operations |
|---|---|---|---|---|---|
| Tổng hợp risk/exception register | A/R | C | R | I | C |
| Đánh giá tác động | C | A/R | R | C | C |
| Đề xuất response | C | R | A/R | C | C |
| Chấp nhận residual risk | C | C | R | A | C |
| Xác nhận acceptance criteria | R | A | C | I | C |
| Quyết định nghiệm thu | R | C | C | A | C |
| Bàn giao open risk | R | C | R | I | A/R |
| Đóng hồ sơ dự án | A/R | C | C | I | C |

R = Responsible, A = Accountable, C = Consulted, I = Informed. Điều chỉnh RACI theo governance và delegation of authority thực tế; mỗi quyết định phải có một người A rõ ràng.

### 14.3. Nguyên tắc không tự duyệt

Người đề xuất ngoại lệ không tự là approver duy nhất. Risk owner không tự chấp nhận rủi ro vượt thẩm quyền. Người thực hiện fix không tự xác nhận defect đã đạt nếu cần independent verification. Các xung đột vai trò phải được ghi và có kiểm soát bù.

## 15. Danh mục rủi ro và ngoại lệ thường gặp trong dự án ERP

### 15.1. Data migration và reconciliation

| Rủi ro/ngoại lệ | Hậu quả | Bằng chứng/kiểm soát |
|---|---|---|
| Mapping sai partner nhưng tổng AR vẫn cân | Aging, collection và statement sai | Đối soát từng partner/document, không chỉ tổng GL |
| Open item bị thiếu hoặc trùng | Sai công nợ và thanh toán | Record-level reconciliation, duplicate check |
| Tồn kho đúng giá trị nhưng sai location/lot | Không tìm được hàng hoặc sai chất lượng | Đối chiếu item/location/lot/status và kiểm kê |
| Asset NBV bị nạp thêm vào GL gross | Ghi nhận tài sản trùng | Đối chiếu gross cost, accumulated depreciation và NBV |
| Delta sau cutoff chưa được xử lý | Thiếu giao dịch phát sinh muộn | Watermark, delta register và cutover sign-off |

### 15.2. UAT và quy trình

- Scenario trọng yếu chưa chạy đủ theo pháp nhân/site.
- Test đạt nhưng không có evidence hoặc version cấu hình.
- Workaround thủ công không có owner, kiểm soát hoặc thời hạn.
- Quy trình ngoại lệ chưa được người dùng và process owner xác nhận.
- Defect đã fixed nhưng chưa regression test.

### 15.3. Security và compliance

- Role thừa quyền hoặc xung đột SoD.
- Emergency access chưa thu hồi.
- User nghỉ việc/chuyển vai trò vẫn còn quyền.
- Dữ liệu nhạy cảm bị hiển thị ngoài phạm vi.
- Nghĩa vụ thuế, hóa đơn, lưu trữ hoặc phê duyệt chưa được xác minh.

Các mục này thường cần review độc lập. Không dùng waiver dự án để bỏ qua yêu cầu bắt buộc.

### 15.4. Integration và technical operations

- Message timeout chưa xác định trạng thái commit.
- Retry có thể tạo duplicate.
- Certificate/interface credential sắp hết hạn.
- Batch phụ thuộc chạy sai thứ tự.
- Monitoring không phát hiện queue backlog.
- Backup job thành công nhưng restore chưa được thử.
- Capacity/performance chưa được xác minh ở workload dự kiến.

### 15.5. Handover và adoption

- Runbook chưa cập nhật theo cấu hình cuối.
- Đội vận hành chưa thực hành tình huống trọng yếu.
- Vendor support contact/SLA chưa rõ.
- Open issue không có người nhận.
- Nhân viên ca đêm hoặc site xa chưa được đào tạo.
- KPI adoption chưa có baseline hoặc owner.

## 16. Ví dụ risk register và exception register

### 16.1. Risk register minh họa

| ID | Risk statement | Inherent | Response/kiểm soát | Residual | Owner/trigger |
|---|---|---:|---|---:|---|
| R-01 | Mapping customer có thể sai, dẫn đến AR/aging sai | 4×5=20 | Crosswalk đầy đủ, record-level reconcile | 2×5=10 | Data owner; trigger là variance theo partner |
| R-02 | Interface ngân hàng có thể retry duplicate payment | 4×5=20 | Idempotency, bank status check, alert queue | 2×5=10 | Integration/Treasury; trigger là timeout không rõ commit |
| R-03 | Role có thể cấp vượt quyền, dẫn đến SoD conflict | 3×5=15 | Role review, privileged access expiry | 2×5=10 | Security owner; trigger là access review fail |
| R-04 | Đội vận hành có thể chưa đủ năng lực xử lý incident | 3×4=12 | Scenario training, reverse shadowing, escalation | 2×4=8 | Operations manager; trigger là assessment chưa đạt |
| R-05 | Restore có thể vượt RTO khi có sự cố | 2×5=10 | Restore drill, đo thời gian và cải thiện recovery | 2×4=8 | Platform owner; trigger là restore test fail |

Điểm chỉ minh họa cách ghi nhận, không phải kết quả đánh giá cho một dự án thực tế. Residual score chỉ được giảm sau khi kiểm soát được triển khai và có evidence.

### 16.2. Exception register minh họa

| ID | Tiêu chí chưa đạt | Phạm vi | Kiểm soát bù | Owner | Hạn/review |
|---|---|---|---|---|---|
| E-01 | Báo cáo quản trị phụ chưa tự động hóa | Một báo cáo nội bộ, không dùng cho báo cáo pháp định | Báo cáo kiểm soát thủ công có reviewer và đối soát | Finance reporting owner | 30 ngày sau nghiệm thu |
| E-02 | Một nhóm user chưa hoàn tất đào tạo nâng cao | Chức năng báo cáo nâng cao, không gồm giao dịch posting | Hạn chế quyền chức năng nâng cao; có lịch đào tạo | Operations training owner | Trước ngày cấp quyền |

Hai ví dụ chỉ có thể được conditional acceptance nếu process owner xác nhận không ảnh hưởng tiêu chí critical, kiểm soát bù hoạt động, approver đúng thẩm quyền và có ngày hết hiệu lực. Nếu báo cáo phụ là báo cáo bắt buộc hoặc user cần quyền để vận hành cốt lõi, quyết định phải thay đổi theo tác động thực tế.

### 16.3. Ví dụ không được chấp nhận ngầm

Một interface payment vẫn có thể tạo duplicate khi retry. Không được ghi “theo dõi sau go-live” rồi đóng dự án. Phải có:

- Mô tả failure mode và số payment có thể bị ảnh hưởng.
- Kiểm soát ngăn retry khi chưa rõ commit.
- Đối chiếu trạng thái với ngân hàng.
- Alert và người trực.
- Test chứng minh không tạo duplicate.
- Risk owner, approver và trigger escalation.

Nếu kiểm soát chưa đủ để bảo vệ thanh toán, đây có thể là no-go chứ không phải ngoại lệ nhẹ.

## 17. Tình huống tổng hợp: nghiệm thu ERP nhiều pháp nhân

### 17.1. Bối cảnh

Công ty Minh Long triển khai ERP cho hai pháp nhân, một nhà máy và ba kho. Phạm vi gồm procure-to-pay, order-to-cash, inventory, finance, interface WMS và ngân hàng. Đến ngày nghiệm thu, dự án có các kết quả:

- AR/AP và GL đã đối soát, không còn variance chưa giải thích.
- Một báo cáo quản trị nội bộ vẫn cần xuất thủ công.
- Nhóm user báo cáo nâng cao tại một kho chưa hoàn tất đào tạo.
- Một interface ngân hàng đã pass test nhưng monitoring cảnh báo queue chưa có người trực ngoài giờ.
- Backup/restore đã diễn tập và đạt mục tiêu.
- Một defect về giao diện không ảnh hưởng giao dịch đã fixed nhưng chưa có regression evidence.

### 17.2. Phân loại

| Mục | Phân loại | Lý do |
|---|---|---|
| Báo cáo nội bộ thủ công | Exception đề nghị conditional acceptance | Tiêu chí tự động hóa chưa đạt; cần xác nhận không phải báo cáo bắt buộc |
| User chưa học báo cáo nâng cao | Readiness gap/exception giới hạn quyền | Năng lực chưa đủ nhưng có thể hạn chế chức năng |
| Queue ngân hàng không có người trực | Risk/operational readiness gap | Payment có thể bị treo ngoài giờ |
| Defect giao diện chưa regression | Defect pending verification | Fix đã triển khai nhưng chưa chứng minh không có side effect |
| Backup/restore đạt | Evidence đạt tiêu chí | Có kết quả diễn tập và xác nhận |

### 17.3. Đánh giá và quyết định

**Báo cáo nội bộ:** Finance owner xác minh báo cáo không thuộc nghĩa vụ pháp định, không được dùng để post hoặc ra quyết định thanh toán. Nếu có report thủ công đã được kiểm tra độc lập, có owner và hạn 30 ngày, sponsor/approver phù hợp có thể xem xét conditional acceptance.

**Đào tạo user:** Không cấp quyền chức năng nâng cao cho người chưa đạt. Lập lịch đào tạo và đánh giá lại. Nếu chức năng này không cần cho tác vụ kho cốt lõi, có thể nghiệm thu có điều kiện trong phạm vi giới hạn.

**Monitoring ngân hàng:** Đây là rủi ro vận hành đối với quy trình thanh toán. Phải chỉ định người trực, alert routing và escalation trước khi chấp nhận vận hành payment. Nếu chưa có khả năng phát hiện và xử lý queue backlog, hoãn nghiệm thu phần interface/payment liên quan.

**Defect giao diện:** Chưa được coi là closed. Hoàn thành regression test và verifier sign-off trước khi tính vào tiêu chí defect closure.

### 17.4. Decision record

Biên bản quyết định phải ghi:

- Mục được chấp nhận có điều kiện và mục bị hoãn.
- Phạm vi pháp nhân/site/user áp dụng.
- Tiêu chí chưa đạt và evidence hiện có.
- Kiểm soát bù và giới hạn sử dụng.
- Risk/exception owner và approver.
- Ngày hết hiệu lực, review date và exit criteria.
- Hệ quả nếu không hoàn tất đúng hạn.

Không ghi chung “dự án được nghiệm thu, các vấn đề còn lại xử lý sau”. Phải phân biệt phần đã nghiệm thu với phạm vi bị giới hạn hoặc chưa được chấp nhận.

## 18. Đóng dự án và bàn giao rủi ro tồn dư

### 18.1. Closure review

Trước khi đóng dự án:

1. Chốt baseline phạm vi và acceptance criteria.
2. Đối chiếu deliverable với requirement và contract.
3. Tổng hợp risk, issue, defect, assumption, dependency và exception.
4. Xác nhận trạng thái từng mục và quyết định.
5. Kiểm tra open item có owner, action, hạn và bằng chứng.
6. Xác nhận nghĩa vụ vendor/warranty/support.
7. Hoàn tất handover tài liệu, quyền truy cập và lịch vận hành.
8. Ghi decision log và closure approval.

### 18.2. Chuyển giao residual risk

Mỗi risk còn tồn tại phải được chuyển sang người có khả năng quản lý trong operations. Handover cần:

- Risk ID và statement.
- Residual likelihood/impact.
- Kiểm soát đang hoạt động.
- Trigger/indicator và contingency.
- Risk owner mới và backup.
- Review cadence.
- Nguồn lực hoặc ngân sách cần thiết.
- Ngày xem xét lại.

Người nhận phải xác nhận trách nhiệm. Không chỉ gửi file register qua email rồi coi là đã bàn giao.

### 18.3. Chuyển giao exception và waiver

Exception còn hiệu lực cần có:

- Decision/waiver ID và bản phê duyệt.
- Phạm vi và giới hạn sử dụng.
- Compensating control.
- Owner và due date.
- Expiry/review date.
- Exit criteria.
- Hướng dẫn xử lý khi hết hạn mà chưa đạt.

Waiver hết hạn không tự động tiếp tục hiệu lực. Cần gia hạn theo thẩm quyền hoặc ngừng áp dụng.

### 18.4. Đóng issue/defect

Chỉ đóng issue/defect khi trạng thái thực tế và evidence đáp ứng điều kiện. Nếu chuyển sang operations, đổi trạng thái thành transferred/open in operations, gán service owner và liên kết ticket/problem record. Không đánh dấu closed trong project register nếu công việc vẫn chưa có người tiếp nhận.

### 18.5. Closure report

Closure report cần trình bày:

- Phạm vi và deliverable đã hoàn thành.
- Tiêu chí nghiệm thu và kết quả.
- Các ngoại lệ/rủi ro được chấp nhận.
- Các mục bị hoãn hoặc chưa nghiệm thu.
- Residual risk và owner mới.
- Nghĩa vụ vendor, warranty và support.
- Bài học kinh nghiệm.
- Quyết định đóng dự án và phê duyệt.

## 19. Bài tập tự thực hành

**Tình huống:** Dự án ERP của doanh nghiệp An Phú đã hoàn tất UAT và go-live cho trụ sở, hai chi nhánh và một kho. Khi chuẩn bị nghiệm thu cuối, nhóm phát hiện:

1. Báo cáo AR tổng khớp GL nhưng hai customer bị hoán đổi số dư.
2. Một interface ngân hàng có retry timeout nhưng chưa chứng minh idempotency.
3. Một nhóm user kho chưa hoàn tất đào tạo role mới.
4. Một báo cáo quản trị nội bộ chưa tự động hóa, hiện có workaround Excel.
5. Một defect đã được vendor đánh dấu fixed nhưng chưa có regression evidence.
6. Backup/restore đã đạt diễn tập.

**Yêu cầu:**

1. Phân loại từng mục thành risk, issue, defect, readiness gap hoặc exception.
2. Viết risk statement cho interface ngân hàng.
3. Xác định impact, likelihood, proximity và residual risk.
4. Xây dựng risk register và exception register có owner, action, trigger và due date.
5. Xác định mục nào là critical và có thể ngăn nghiệm thu.
6. Đề xuất kiểm soát bù cho báo cáo Excel và nhóm user chưa đào tạo.
7. Xác định bằng chứng cần có để đóng defect.
8. Đề xuất conditional acceptance hay no-go và ai có thẩm quyền quyết định.
9. Lập decision record và kế hoạch bàn giao residual risk.
10. Xác định điều kiện để đóng dự án mà không bỏ sót nghĩa vụ vận hành.

### 19.1. Gợi ý tự đối chiếu

- Hai customer bị hoán đổi là issue/data defect đã xảy ra; tổng AR khớp không chứng minh dữ liệu đúng theo đối tác. Nếu chưa sửa và xác minh, đây là mục trọng yếu.
- Interface retry chưa chứng minh idempotency là risk cao liên quan payment; cần test, kiểm tra trạng thái commit, đối soát ngân hàng và người trực.
- User kho chưa đào tạo là readiness gap; giới hạn role/chức năng và đào tạo lại có thể là kiểm soát bù nếu không ảnh hưởng tác vụ cốt lõi.
- Báo cáo Excel là exception đề nghị xem xét, chỉ chấp nhận nếu không phải báo cáo bắt buộc, có đối soát, reviewer, owner và hạn.
- Defect fixed nhưng thiếu regression evidence vẫn pending verification.
- Backup/restore đạt có thể được đánh dấu evidence pass nhưng không thay thế các tiêu chí khác.
- Quyết định conditional acceptance phải tách từng mục, đúng authority, có expiry/review date và exit criteria.
- Residual risk phải có operations owner mới xác nhận tiếp nhận.

## 20. Checklist nghiệm thu và đóng dự án minh bạch

### Phân loại và ghi nhận

- [ ] Risk, issue, defect, assumption, dependency, change và exception được phân biệt.
- [ ] Mỗi mục có ID, mô tả cụ thể, phạm vi và bằng chứng.
- [ ] Sự kiện đã xảy ra không còn bị giữ ở trạng thái risk thuần túy.
- [ ] Không có mục “theo dõi sau” thiếu owner hoặc hạn.

### Đánh giá và ứng phó

- [ ] Likelihood, impact, proximity và residual risk được đánh giá.
- [ ] Risk statement nêu nguyên nhân, sự kiện và hậu quả.
- [ ] Response có action, owner, trigger và contingency.
- [ ] Residual score chỉ giảm khi kiểm soát có evidence.
- [ ] Rủi ro vượt khẩu vị được escalate đúng cấp.

### Ngoại lệ và nghiệm thu

- [ ] Exception register có criterion, reason, impact, control, approver và expiry.
- [ ] Waiver nêu rõ yêu cầu được miễn, phạm vi và thời hạn.
- [ ] Không waiver nghĩa vụ pháp lý/thuế/bảo mật/kiểm soát bắt buộc.
- [ ] Acceptance criteria đo được và có evidence.
- [ ] Critical criteria được xem riêng, không bị điểm trung bình che.
- [ ] Conditional acceptance có điều kiện, owner và exit criteria.
- [ ] No-go được áp dụng khi còn lỗi/rủi ro trọng yếu chưa kiểm soát.

### Quyết định và bàn giao

- [ ] Decision log có lựa chọn, lý do, authority và phạm vi chấp nhận.
- [ ] Evidence pack truy được tới requirement, test, defect và approval.
- [ ] Risk/exception còn lại có operations owner xác nhận tiếp nhận.
- [ ] Issue/defect chuyển giao có SLA, workaround và ticket liên kết.
- [ ] Vendor/warranty/support obligation được xác nhận.
- [ ] Closure report nêu rõ phần đã nghiệm thu và phần chưa nghiệm thu.

**Kết quả cần đạt** là không có rủi ro hoặc ngoại lệ bị bỏ qua ngầm. Mọi điểm chưa đạt phải được xử lý, hoãn, giới hạn phạm vi hoặc chấp nhận bởi đúng người có thẩm quyền; quyết định có bằng chứng, thời hạn và owner theo dõi. Dự án chỉ được đóng khi tổ chức hiểu rõ điều gì đã hoàn thành, điều gì còn tồn tại và ai chịu trách nhiệm sau khi đội dự án rút đi.
