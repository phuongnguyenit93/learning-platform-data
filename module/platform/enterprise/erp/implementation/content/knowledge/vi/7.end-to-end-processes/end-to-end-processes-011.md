# Từ lịch sử thao tác đến sơ đồ biến thể thực tế và điểm kiểm soát bị bỏ qua

> **Chương:** Quy trình xuyên suốt  
> **Học phần:** ERP_IMPLEMENTATION — Lập kế hoạch và triển khai ERP từ lựa chọn giải pháp, khảo sát chênh lệch đến nghiệm thu và hỗ trợ vận hành. Phạm vi học phần bao gồm tích hợp, phân quyền, di chuyển và đối soát dữ liệu, kiểm thử liên phòng ban và chuyển đổi hệ thống.

## 1. Mục tiêu học tập

Sau bài học, người học có thể:

1. Chuyển lịch sử thao tác của ERP và các hệ thống liên quan thành **nhật ký sự kiện (event log)** có mã hồ sơ, hoạt động, thời điểm và chủ thể thực hiện.
2. Tái dựng **biến thể quy trình thực tế (process variants)**, tính tỷ lệ xuất hiện, thời gian chờ, công việc làm lại và các điểm chuyển giao phòng ban.
3. Đối chiếu đường đi thực tế với quy trình được duyệt để nhận diện **dấu hiệu bước kiểm soát bị bỏ qua**, sai thứ tự hoặc thực hiện bởi vai trò không phù hợp.
4. Phân biệt **thiếu dữ liệu log**, **ngoại lệ nghiệp vụ được phép**, **điểm yếu kiểm soát** và **vi phạm đã được xác minh**.
5. Chuyển phát hiện thành yêu cầu TO-BE, fit-gap, kiểm soát phân quyền, thiết kế tích hợp, di chuyển dữ liệu và kịch bản SIT/UAT.

## 2. Vì sao lịch sử thao tác khác sơ đồ quy trình chuẩn?

Khi khảo sát ERP, chủ quy trình thường mô tả một đường đi dự kiến: tạo đề nghị, duyệt, lập đơn, nhận hàng, đối chiếu hóa đơn, hạch toán rồi thanh toán. Trên thực tế có nhiều biến thể:

- Đơn mua xuất hiện trước khi tìm thấy dấu vết phê duyệt đề nghị mua.
- Hóa đơn đến trước phiếu nhập kho nhưng được giữ chờ cho đến khi có hàng và đối chiếu đạt.
- Chênh lệch đơn giá khiến hóa đơn qua thêm một vòng phê duyệt.
- Người nhập hóa đơn và người duyệt chênh lệch dùng cùng tài khoản hoặc cùng danh tính.
- Bản ghi được gửi lại sau lỗi tích hợp, tạo nhiều sự kiện kỹ thuật cho một nghiệp vụ.
- Một đơn mua được nhận nhiều đợt hoặc được thanh toán từng phần.

**Sơ đồ quy trình chuẩn** cho biết *nên làm gì, theo thứ tự nào và ai chịu trách nhiệm*. **Event log** cho biết *những sự kiện nào được hệ thống ghi nhận, vào lúc nào và bởi ai*. Phương pháp phân tích dấu vết để khám phá, kiểm tra sự phù hợp và theo dõi quy trình thường gọi là **process mining**.

| Góc nhìn | Câu hỏi chính | Đầu ra phục vụ ERP |
|---|---|---|
| Quy trình tham chiếu | Chính sách, bước bắt buộc, biến thể hợp lệ và phân quyền là gì? | BPMN/lưu đồ, quy tắc nghiệp vụ, ma trận quyền |
| Lịch sử thao tác | Hoạt động nào được ghi nhận, khi nào, bởi ai? | Event log, trace theo hồ sơ |
| Khám phá biến thể | Có những chuỗi thực tế nào, tần suất và thời gian bao nhiêu? | Bản đồ biến thể, bảng KPI |
| Kiểm tra phù hợp | Chuỗi thực tế khác chính sách ở đâu? | FLAG, UNKNOWN, biên bản xác minh |
| Cải tiến/thiết kế | Cấu hình, dữ liệu, tích hợp và quyền cần thay đổi thế nào? | Fit-gap, yêu cầu, SIT/UAT, tiêu chí nghiệm thu |

Không phải mọi biến thể khác đường đi chuẩn đều sai. Một luồng nhận hàng từng phần có thể được phép, còn một chuỗi trông bình thường vẫn có thể vi phạm phân tách nhiệm vụ nếu người tạo và người duyệt là cùng người.

## 3. Thiết kế nhật ký sự kiện liên phòng ban

### 3.1. Cấu trúc tối thiểu

| Trường | Ý nghĩa | Giá trị ví dụ |
|---|---|---|
| **case_id** | Mã hồ sơ hoặc trường hợp đang phân tích | P2P-009 |
| **event_id** | ID bất biến/duy nhất để truy vết sự kiện nguồn | E0902 |
| **activity** | Tên hoạt động nghiệp vụ đã chuẩn hóa | PO_CREATED |
| **event_time** | Mốc thời gian với quy ước múi giờ rõ | 2026-10-09T08:30:00+07:00 |
| **actor_id / role** | Người hoặc tài khoản thực thi và vai trò liên quan | U21 / Buyer |
| **source_system** | Ứng dụng tạo sự kiện | Procurement |
| **source_record_id** | Khóa chứng từ/bản ghi trong nguồn | PO-2026-0909 |
| **outcome** | Kết quả thao tác như đạt, lệch, bị từ chối | approved, passed, rejected |
| **org/location** | Đơn vị, nhà máy, kho hoặc nơi phát sinh | C01 / WH02 |

Cần bổ sung theo mục đích: trạng thái trước/sau, thời gian bắt đầu và kết thúc, giá trị giao dịch, tiền tệ, ngưỡng phê duyệt, phiên bản chính sách, tài khoản ủy quyền, correlation ID, retry ID và các khóa nối PR–PO–GR–Invoice–Payment. Phải phân biệt **thời điểm nghiệp vụ có hiệu lực** với **thời điểm người dùng ghi dữ liệu vào hệ thống** khi có nhập hồi tố.

Ví dụ một số sự kiện thuộc hồ sơ mua hàng giả định:

| case_id | event_id | event_time (UTC+07) | activity | actor_id | outcome |
|---|---|---|---|---|---|
| P2P-009 | E0901 | 2026-10-09 08:00 | PR_CREATED | U01 | created |
| P2P-009 | E0902 | 2026-10-09 08:30 | PO_CREATED | U21 | created |
| P2P-009 | E0903 | 2026-10-09 11:00 | GR_POSTED | U31 | posted |
| P2P-009 | E0904 | 2026-10-09 15:00 | AP_INVOICE_CAPTURED | U41 | captured |
| P2P-009 | E0905 | 2026-10-09 16:00 | MATCH_CHECKED | SVC_AP | passed |
| P2P-009 | E0906 | 2026-10-09 16:20 | AP_POSTED | U42 | posted |
| P2P-009 | E0907 | 2026-10-10 09:00 | PAYMENT_POSTED | U51 | posted |

Trong ví dụ này **không tìm thấy sự kiện PR_APPROVED** trước PO_CREATED. Đây mới là **dấu hiệu cần xác minh**: có thể phê duyệt bị bỏ qua, nhưng cũng có thể phê duyệt qua email, qua cổng khác, hoặc dữ liệu bị thiếu khi trích xuất.

### 3.2. Chọn đúng đối tượng để xây case

Điểm khó nhất không phải vẽ mũi tên, mà là xác định những sự kiện nào thực sự thuộc cùng một hồ sơ.

| Mục tiêu khảo sát | Định nghĩa case khả dĩ | Nguy cơ nếu chọn sai |
|---|---|---|
| Thời gian duyệt yêu cầu mua | Một PR | Một PR có thể tạo nhiều PO |
| Thời gian hoàn thành nhận hàng | Một PO hoặc một dòng PO | Một PO có thể nhận nhiều lần |
| Đối chiếu hóa đơn trước ghi AP | Một hóa đơn AP | Hóa đơn có thể liên kết nhiều PO và GR |
| Quy trình P2P toàn vòng | Tập chứng từ có quan hệ được định nghĩa rõ | Nhiều–nhiều gây trùng sự kiện và sai thứ tự |
| Giao dịch kho | Một giao dịch nhập/xuất/điều chỉnh có ID nguồn | Ghi nhận đảo hoặc sửa bị xem là giao dịch mới |

Nếu một PO có hai phiếu nhận và ba hóa đơn, việc ép mọi sự kiện vào một chuỗi đơn giản có thể tạo ra **thứ tự giả**. Khi quan hệ phức tạp, dùng phân tích theo nhiều đối tượng (object-centric), tách phép đo theo hóa đơn hoặc dòng PO, hoặc dựng quan hệ chứng từ riêng và công bố quy tắc ghép.

### 3.3. Hai lớp lịch sử cần tách

**Business events** thể hiện sự kiện nghiệp vụ như tạo PO, nhập kho, đối chiếu, ghi công nợ. **Technical events** thể hiện thông điệp API, retry, timeout, token và lỗi kết nối. Năm lần retry cùng một yêu cầu có thể tạo năm sự kiện kỹ thuật nhưng chỉ **một giao dịch nghiệp vụ**.

Giữ hai lớp này có liên kết qua source ID/correlation ID sẽ giúp nhóm triển khai vừa đo quy trình đầu cuối vừa điều tra lỗi tích hợp mà không làm sai tần suất biến thể.

## 4. Chuẩn hóa và kiểm tra chất lượng log

### 4.1. Quy trình chuẩn bị

1. **Chốt phạm vi** theo quy trình, pháp nhân, kho/nhà máy, nhóm vai trò, loại chứng từ và kỳ dữ liệu.
2. **Lập danh mục hệ thống**: mua hàng, kho/WMS, tài chính/AP, cổng duyệt, ngân hàng, tích hợp và bảng tính ngoài hệ thống khi có.
3. **Xây mapping chứng từ**: PR → PO → GR → Invoice → Payment, gồm trường hợp một–nhiều và nhiều–nhiều.
4. **Chuẩn hóa hoạt động**: chỉ gộp “Approved”, “Released” và “Confirmed” khi thực sự mang cùng nghĩa nghiệp vụ.
5. **Chuẩn hóa thời gian**: múi giờ, thời gian hệ thống, thời gian hiệu lực, thứ tự các sự kiện cùng timestamp.
6. **Giữ dấu vết nguồn**: event ID, record ID, trạng thái, phiên bản mapping và nhật ký lỗi trích xuất.
7. **Đánh giá độ bao phủ**: bao nhiêu hồ sơ nối được ID, hệ thống nào thiếu log, case nào thiếu sự kiện bắt đầu/kết thúc.
8. **Gắn actor và quyền** theo thời điểm giao dịch; role hiện tại không đủ để xác minh quyền trong quá khứ.
9. **Bảo vệ dữ liệu**: phân quyền log nguyên bản, ẩn định danh không cần thiết trong báo cáo và tuân thủ thời hạn lưu giữ.

### 4.2. Các lỗi dữ liệu làm sai bản đồ

| Vấn đề | Sai lệch có thể tạo ra | Cách kiểm tra |
|---|---|---|
| Phê duyệt qua cổng ngoài ERP nhưng không trích log | Sơ đồ thiếu bước duyệt | Tra chứng từ nguồn, cổng duyệt hoặc email có kiểm soát |
| Phiếu nhận nhập hồi tố | Thứ tự nhận hàng–hạch toán sai | Đối chiếu thời gian thực tế và thời gian ghi log |
| Một PR sinh nhiều PO | Nhân đôi hoạt động duyệt hoặc nhận hàng | Kiểm tra khóa nối và granularity của case |
| Đồng hồ hệ thống không đồng bộ | Hoạt động dường như xảy ra trước nguyên nhân | Chuẩn hóa timezone, sai lệch đồng hồ, độ phân giải |
| Retry bị tính như chứng từ mới | Phóng đại số đơn hoặc vòng lặp | So source ID, idempotency key và log nghiệp vụ |
| Log hết hạn lưu giữ | Case cũ trông như bỏ qua bước đầu | Giới hạn kỳ quan sát, đánh dấu UNKNOWN |
| Tài khoản chung hoặc service account | Không xác định được người chịu trách nhiệm | Kết hợp log danh tính, ủy quyền, phê duyệt ngoại lệ |
| Chỉ xuất trạng thái cuối cùng | Không thấy sửa, hủy hoặc duyệt lại | Yêu cầu change history và sự kiện vòng đời |

**Thiếu sự kiện trong log không tương đương không thực hiện sự kiện.** Đánh giá chất lượng nguồn dữ liệu là điều kiện bắt buộc trước khi gọi một bước kiểm soát là “bị bỏ qua”.

## 5. Tái dựng biến thể quy trình thực tế

### 5.1. Từ event log đến trace và variant

**Trace** là chuỗi sự kiện của một case theo thứ tự đáng tin cậy. Có thể dựng sơ đồ bằng phương pháp sau:

~~~text
Với mỗi case đủ điều kiện:
    thu tất cả business events và giữ ID nguồn
    kiểm tra timestamp, mối quan hệ và thứ tự sự kiện
    chuẩn hóa activity theo mapping đã phê duyệt
    tạo chữ ký trace = chuỗi tên activity theo thứ tự
    lưu outcome, actor và điều kiện nghiệp vụ để đánh giá riêng
Nhóm các case có cùng chữ ký trace thành biến thể
Tính số case duy nhất, tỷ lệ, thời gian và danh sách case chi tiết
~~~

Khi nhiều sự kiện có cùng timestamp, chỉ dùng event_id để xác định thứ tự nếu event_id hoặc sequence nguồn thực sự mã hóa thứ tự; nếu không, đánh dấu thứ tự chưa rõ. Chuỗi cùng hoạt động có thể có kiểm soát khác nhau vì **kết quả đối chiếu và người duyệt** khác nhau.

### 5.2. Ví dụ 12 hồ sơ P2P

> **Dữ liệu giả định phục vụ học tập:** Có 12 case, mã P2P-001 đến P2P-012, thuộc cùng phạm vi và kỳ quan sát; mỗi case trong ví dụ gồm một PR, một PO, một lần nhận hàng, một hóa đơn và một lần thanh toán. Đây chỉ là mô hình đơn giản để luyện cách khám phá biến thể, không mô tả cấu trúc mọi quy trình mua hàng trong thực tế.

| Ký hiệu | Hoạt động |
|---|---|
| **P** | PR_CREATED — tạo đề nghị mua |
| **A** | PR_APPROVED — duyệt đề nghị mua |
| **O** | PO_CREATED — lập đơn mua |
| **R** | GR_POSTED — ghi nhận hàng đã nhận |
| **I** | AP_INVOICE_CAPTURED — nhận hóa đơn |
| **M** | MATCH_CHECKED — kiểm tra đối chiếu PO, GR và hóa đơn |
| **H** | VARIANCE_APPROVED — duyệt chênh lệch khi M không đạt |
| **B** | AP_POSTED — ghi nhận công nợ |
| **T** | PAYMENT_POSTED — ghi nhận thanh toán |

Giả định **chính sách đã duyệt** yêu cầu A trước O; M chỉ có ý nghĩa sau khi có O, R và I; nếu M không đạt thì H do người có quyền thực hiện trước B; B phải có trước T. Hệ thống có thể nhận hóa đơn trước hàng, nhưng không ghi B trước khi có đối chiếu hợp lệ.

| Biến thể | Chuỗi hoạt động | Case | Số case | Tỷ lệ |
|---|---|---|---:|---:|
| **V1** | P → A → O → R → I → M → B → T | P2P-001 đến P2P-005 | **5** | **41,7%** |
| **V2** | P → A → O → R → I → M → H → B → T | P2P-006 đến P2P-008 | **3** | **25,0%** |
| **V3** | P → O → R → I → M → B → T | P2P-009, P2P-010 | **2** | **16,7%** |
| **V4** | P → A → O → I → R → M → B → T | P2P-011, P2P-012 | **2** | **16,7%** |
| **Tổng** | **4 biến thể, 12 case duy nhất** | | **12** | **100,0%*** |

*Tổng tỷ lệ của bốn dòng khi làm tròn một chữ số là 100,1%; tổng chính xác là 12/12 = 100%.*

**Cách diễn giải:**

- **V1** có trình tự hoạt động như dự kiến, nhưng phải kiểm tra actor, kết quả M và chứng từ mới biết kiểm soát có được thực thi đúng.
- **V2** có thêm H. Đây có thể là **ngoại lệ được kiểm soát**, nếu kết quả M thực sự lệch và H được phê duyệt hợp lệ.
- **V3** có hai case **không thấy A trong log**. Cần xác minh phê duyệt ngoài hệ thống, miễn duyệt theo chính sách hoặc log thiếu.
- **V4** có I trước R, nhưng đối chiếu M và ghi công nợ B đều sau R. Đây có thể là **biến thể được phép**.

Không được cộng tỷ lệ V2 + V3 + V4 thành “tỷ lệ sai phạm”. Số biến thể nhiều không tự chứng minh quy trình yếu, và việc một đường đi phổ biến cũng không chứng minh quy trình được kiểm soát tốt.

### 5.3. Biểu diễn các nhánh thực tế

~~~mermaid
flowchart TD
    P[PR được tạo] --> A{Đã có bằng chứng duyệt trước PO?}
    A -->|Có| O[PO được tạo]
    A -->|Không thấy trong log| Q[Gắn cờ nghi vấn và xác minh]
    Q --> O
    O --> X{Sự kiện nào đến trước?}
    X -->|Nhận hàng trước| R[GR được ghi nhận]
    R --> I[Hóa đơn được tiếp nhận]
    X -->|Hóa đơn trước| I2[Hóa đơn được tiếp nhận]
    I2 --> R2[GR được ghi nhận]
    I --> M[Đối chiếu ba bên]
    R2 --> M
    M --> C{Kết quả đối chiếu}
    C -->|Đạt| B[Ghi nhận AP]
    C -->|Lệch| H[Phê duyệt chênh lệch theo quyền]
    H --> B
    B --> T[Thanh toán]
~~~

Đây là sơ đồ **phân tích biến thể**, không phải quy trình cho phép bỏ qua duyệt. Nhánh “không thấy trong log” là một **trường hợp cần điều tra**, không phải sự chấp thuận để tạo PO thiếu kiểm soát.

## 6. Quy tắc phát hiện kiểm soát có thể bị bỏ qua

**Conformance checking** đối chiếu sự kiện với quy tắc tham chiếu theo thứ tự, điều kiện, kết quả và vai trò. Việc có một hoạt động trong trace không đủ chứng minh kiểm soát đã đạt nếu thực hiện **sau thời điểm bắt buộc**, bởi **người không có thẩm quyền** hoặc với **kết quả không hợp lệ**.

| Mã | Quy tắc kiểm soát giả định | Bằng chứng cần kiểm tra | Dấu hiệu nghi vấn |
|---|---|---|---|
| **CTL-01** | PR cần duyệt hợp lệ trước khi lập PO | PR–PO, thời gian duyệt, vai trò và hạn mức | Có PO nhưng không tìm thấy A hợp lệ trước đó |
| **CTL-02** | AP chỉ ghi khi có GR, hóa đơn và đối chiếu phù hợp | PO–GR–Invoice, kết quả M, thời điểm B | B trước M hoặc trước R/I cần thiết |
| **CTL-03** | M không đạt vượt ngưỡng phải được phê duyệt chênh lệch trước B | Kết quả M, ngưỡng, actor H, quyền và thời gian | B được ghi khi chưa có H hợp lệ |
| **CTL-04** | Người nhập hóa đơn không tự phê duyệt chênh lệch khi chính sách yêu cầu độc lập | Actor nhập I, actor duyệt H, role/ủy quyền theo thời điểm | Hai actor là cùng người mà không có ngoại lệ hợp lệ |
| **CTL-05** | Thanh toán chỉ xảy ra sau ghi AP, do vai trò được phép | Thời gian B/T, actor, quyền và trạng thái | T trước B hoặc thiếu quyền thực hiện |
| **CTL-06** | Retry tích hợp không tạo chứng từ nghiệp vụ trùng | Source ID, correlation ID, idempotency key, trạng thái nguồn/đích | Một giao dịch nguồn sinh hai bản ghi nghiệp vụ |

Các quy tắc cần **process owner và bộ phận kiểm soát xác nhận**, có phiên bản và ngày hiệu lực; không dùng quy tắc của kỳ mới để kết luận trường hợp ở kỳ cũ khi chính sách đã thay đổi. Cần mô hình hóa ngoại lệ hợp lệ như mua khẩn cấp, mua dịch vụ hoặc ủy quyền trong hạn mức.

### 6.1. Trạng thái kết luận có kiểm soát

| Trạng thái | Ý nghĩa | Hành động |
|---|---|---|
| **PASS** | Có bằng chứng phù hợp với quy tắc áp dụng | Lưu bằng chứng và thời kỳ kiểm tra |
| **FLAG** | Có dấu hiệu sai thứ tự, thiếu bước hoặc sai quyền | Giao người xác minh với case ID cụ thể |
| **UNKNOWN** | Nguồn dữ liệu, case ID, thời gian hoặc lịch sử quyền chưa đủ để kết luận | Bổ sung log hoặc tài liệu ngoài hệ thống |
| **EXCEPTION APPROVED** | Biến thể được cho phép với bằng chứng và quyền hợp lệ | Ghi loại ngoại lệ và điều kiện chấp nhận |
| **CONFIRMED CONTROL GAP** | Đã xác minh kiểm soát thiếu hoặc không vận hành đúng | Đánh giá rủi ro, lập yêu cầu sửa và bằng chứng nghiệm thu |

**FLAG không đồng nghĩa vi phạm**, và **UNKNOWN không được tính là PASS**. Với kiểm soát trọng yếu, việc không thể chứng minh lịch sử duyệt có thể tự nó là một khoảng trống kiểm soát cần xử lý.

### 6.2. Quy tắc kiểm tra mẫu

~~~text
Với từng PO:
    nếu quan hệ PR–PO hoặc nguồn log phê duyệt chưa được xác minh:
        CTL-01 = UNKNOWN
    nếu có sự kiện PR_APPROVED hợp lệ trước PO_CREATED:
        CTL-01 = PASS
    nếu đã xác minh nguồn log đầy đủ nhưng thiếu phê duyệt hợp lệ:
        CTL-01 = FLAG, chuyển xác minh chứng từ và chính sách

Với từng hóa đơn:
    xác định đầy đủ PO, GR và kết quả MATCH_CHECKED
    nếu M không đạt, kiểm tra H có quyền và độc lập theo chính sách
    không dùng sự xuất hiện của H để tự động coi CTL-04 đã đạt
~~~

Khi sự kiện có timestamp không đáng tin hoặc bị ghi hồi tố, không dùng thứ tự máy móc để khẳng định kiểm soát bị bỏ qua. Phải đối chiếu bằng chứng thực tế và mốc hiệu lực nghiệp vụ.

## 7. Xác minh ba case cụ thể

### 7.1. P2P-009: không thấy PR_APPROVED

P2P-009 thuộc biến thể V3: **P → O → R → I → M → B → T**, nên công cụ có thể gắn cờ CTL-01.

| Giả thuyết | Cần thu bằng chứng nào? | Cách kết luận |
|---|---|---|
| PR thực sự chưa được duyệt | Chính sách, chứng từ liên quan, log đầy đủ các cổng duyệt | Nếu không có ngoại lệ hợp lệ: xác minh điểm yếu, phân tích nguyên nhân |
| Người có quyền đã duyệt ngoài ERP | Email/cổng duyệt, ID PR, thời điểm, người và quyền | Bước duyệt có thể hợp lệ; log ERP/ánh xạ chưa đầy đủ |
| PR được miễn duyệt theo chính sách | Loại mua, số tiền, hạn mức, hiệu lực chính sách | Biến thể hợp lệ nếu đủ điều kiện |
| Log hoặc khóa liên kết trích xuất bị thiếu | Mapping PR–PO, log gốc, bộ lọc, đồng bộ thời gian | UNKNOWN, bổ sung dữ liệu trước khi đánh giá |

Trong ví dụ, **2/12 case (16,7%) không có dấu vết A trên trace**. Không được báo cáo “16,7% đơn mua vi phạm phê duyệt” vì chưa có xác minh, và không ngoại suy tỷ lệ từ 12 case giả định này ra toàn doanh nghiệp.

### 7.2. P2P-007: đủ bước nhưng nghi vấn xung đột vai trò

P2P-007 thuộc V2. Giả sử dữ liệu sự kiện bổ sung như sau:

| Sự kiện | Actor | Outcome |
|---|---|---|
| AP_INVOICE_CAPTURED | U40 | Hóa đơn được nhập |
| MATCH_CHECKED | SVC_AP | Lệch giá vượt ngưỡng |
| VARIANCE_APPROVED | U40 | Chênh lệch được phê duyệt |
| AP_POSTED | U42 | Công nợ được ghi |

Mặc dù trace có **H trước B**, người nhập hóa đơn và người duyệt chênh lệch đều mang actor **U40**. Nếu chính sách yêu cầu người duyệt độc lập, đây là **dấu hiệu rủi ro phân tách nhiệm vụ (Segregation of Duties — SoD)**. Cần đối chiếu actor với danh tính thật, quyền theo thời điểm, phê duyệt ủy quyền, chính sách ngoại lệ và bằng chứng gốc. Nếu tài khoản chung hoặc dịch vụ, nhận dạng cá nhân cũng có thể thiếu tin cậy.

**Kết luận đúng ở thời điểm phát hiện:** CTL-04 cần được xác minh; không đánh dấu PASS chỉ vì có bước H, cũng không kết luận ngay rằng có gian lận.

### 7.3. P2P-011: hóa đơn xuất hiện trước phiếu nhận

P2P-011 thuộc V4: **P → A → O → I → R → M → B → T**. Nhà cung cấp có thể gửi hóa đơn trước ngày giao. Nếu hệ thống giữ hóa đơn chờ, sau đó nhận hàng, chạy đối chiếu đạt rồi mới ghi công nợ, luồng này **có thể hợp lệ** theo chính sách giả định.

Điều cần kiểm tra là **B không xảy ra khi thiếu dữ liệu nhận hàng hoặc chưa đáp ứng đối chiếu**, chứ không bắt buộc mọi doanh nghiệp phải nhận hàng trước khi nhận được hóa đơn. Trường hợp mua dịch vụ không có phiếu kho cần được định nghĩa bằng quy tắc nghiệm thu dịch vụ hoặc kiểm soát tương đương, nếu thuộc phạm vi triển khai.

## 8. Đo tần suất, thời gian và mức độ tuân thủ

| KPI | Cách tính/diễn giải | Điều kiện để phép đo đáng tin |
|---|---|---|
| **Tỷ lệ biến thể** | Số case của biến thể / tổng số case đủ điều kiện | Mỗi case được đếm một lần, phân nhóm rõ |
| **Tỷ lệ case có FLAG** | Case có ít nhất một FLAG / tổng case đã đánh giá | Phân biệt số case với số FLAG |
| **Tỷ lệ UNKNOWN** | Case thiếu bằng chứng / case cần đánh giá quy tắc | Không tính UNKNOWN vào PASS hay vi phạm |
| **Lead time P2P** | Thời điểm kết thúc − thời điểm bắt đầu quy ước | Xác định có tính case đang mở và ngày ngoài giờ không |
| **Thời gian chờ phê duyệt** | Thời điểm A − lúc đề nghị được gửi duyệt | Phân biệt thời gian trôi qua với giờ làm thực |
| **Tỷ lệ rework** | Case phải sửa/duyệt lại / tổng case đủ điều kiện | Không nhầm với nhiều lần nhận hàng hợp lệ |
| **Thời gian xử lý ngoại lệ** | Lúc kết thúc xử lý H − lúc M gắn cờ | Cần timestamp đáng tin, kiểm tra phân vị cao |
| **Tỷ lệ kiểm soát hợp lệ** | Case có bằng chứng đáp ứng / case đã xác minh đủ dữ liệu | Báo riêng số UNKNOWN và ngoại lệ được phép |

Ở mẫu minh họa: V1 có **5/12 = 41,7%**, V2 có **3/12 = 25%**, V3 có **2/12 ≈ 16,7%** và V4 có **2/12 ≈ 16,7%**. Không thể cộng tỷ lệ của V2, V3, V4 để tính tỷ lệ vi phạm. Ở P2P-007 có thêm dấu hiệu CTL-04, nhưng chưa thể tính tỷ lệ SoD của toàn bộ mẫu nếu chưa xem actor các case còn lại.

### 8.1. Đo thời gian chờ đúng ngữ nghĩa

Ví dụ thời gian từ PR được gửi đến A là **36 giờ theo đồng hồ**. Con số này không đồng nghĩa 36 giờ công của người duyệt. Phải xem lịch làm việc, ngày nghỉ, ca vận hành, thời điểm yêu cầu thực sự sẵn sàng và chính sách SLA.

Nên công bố **median và các phân vị cao** bên cạnh trung bình để tránh vài trường hợp chờ cực lâu làm sai diễn giải. Phân nhóm theo pháp nhân, kho, vai trò, loại mua và giá trị. Nếu chỉ phân tích case đã thanh toán xong, những hồ sơ **còn mở và bị kẹt** sẽ biến mất khỏi thống kê, gây sai lệch đánh giá lead time.

### 8.2. Biến thể hiếm không nhất thiết ít quan trọng

Một giao dịch điều chỉnh sau khóa kỳ có thể xuất hiện rất ít nhưng rủi ro cao. Không xóa các biến thể hiếm khỏi **danh mục phát hiện** chỉ vì muốn sơ đồ dễ đọc. Có thể ẩn bớt các nhánh trên biểu đồ tổng quan, nhưng phải giữ dữ liệu gốc và báo cáo riêng cho các trường hợp ảnh hưởng tài chính, pháp lý, quyền hoặc an toàn vận hành.

## 9. Quy trình từ log đến kết luận có thể kiểm chứng

### Bước 1 — Đặt câu hỏi khảo sát

Ví dụ: PO có được tạo sau duyệt PR? B có được ghi sau đối chiếu hợp lệ? Những hồ sơ nào chờ H lâu hơn chính sách? Những thao tác nào lặp lại hoặc qua Excel ngoài ERP?

### Bước 2 — Xác nhận mô hình tham chiếu

Làm việc với process owner, key user tại các địa điểm và Finance/kiểm soát để thống nhất:

- Đường đi chuẩn và các ngoại lệ hợp lệ.
- Điểm bắt đầu, kết thúc, cách chọn case và quan hệ giữa chứng từ.
- Kiểm soát bắt buộc, thứ tự, vai trò, điều kiện miễn duyệt và quyền ủy quyền.
- Phiên bản chính sách, ngày hiệu lực, cơ sở dữ liệu và bằng chứng chấp nhận.

### Bước 3 — Thu và kiểm tra event log

Thu log từ nguồn có quyền truy cập hợp lệ, nối khóa giữa hệ thống và đối soát số lượng chứng từ với báo cáo gốc. Ghi rõ case không nối được, log thiếu bước, sự kiện trùng kỹ thuật và các nguồn chỉ có email/giấy. Bảo lưu dữ liệu nguyên bản theo chính sách, sử dụng bản phân tích có phân quyền.

### Bước 4 — Tái dựng trace và biến thể

Chuẩn hóa tên hoạt động, thứ tự, trạng thái; nhóm trace theo cấu trúc đã công bố. Tính số case, tỷ lệ, thời gian chờ, bước làm lại và danh sách case drill-down. Giữ các thông tin outcome và actor dù chúng không hiện trong chuỗi biến thể tóm tắt.

### Bước 5 — Chạy kiểm tra phù hợp

Áp quy tắc CTL vào log, đánh dấu PASS/FLAG/UNKNOWN và lưu case ID, quy tắc, chứng từ, thời điểm, bằng chứng hiện có và thiếu. Không gộp nhiều cảnh báo trên cùng case thành nhiều “case vi phạm”.

### Bước 6 — Xác minh với người làm và người kiểm soát

Chọn case từ nhóm biến thể phổ biến, hiếm, FLAG rủi ro cao và UNKNOWN; thực hiện walkthrough với người nhập, người phê duyệt, kho, AP và IT. Kiểm tra tài liệu, thời hạn quyền, nhật ký thay đổi, lý do ngoại lệ, lịch sử tích hợp và mốc dữ liệu.

### Bước 7 — Chốt nguyên nhân và đưa vào thiết kế ERP

Với điểm yếu đã xác minh, quyết định sửa chính sách, workflow, phân quyền, dữ liệu chủ, tích hợp, giám sát hoặc giữ bước kiểm soát thủ công có bằng chứng. Xác định mã yêu cầu, chủ sở hữu, mức ưu tiên, ảnh hưởng triển khai, thời hạn và kịch bản kiểm thử.

## 10. Sổ phát hiện và đường truy vết sang TO-BE

Sổ **conformance finding register** tối thiểu:

| Trường | Nội dung |
|---|---|
| Finding ID | Mã riêng, ví dụ FND-P2P-01 |
| Process/variant/case | P2P, V3, P2P-009 và danh sách hồ sơ liên quan |
| Control ID/version | CTL-01 và phiên bản quy tắc áp dụng |
| Mô tả phát hiện | Không thấy PR_APPROVED trước PO_CREATED |
| Tỷ lệ và mẫu số | Số case được gắn cờ, quần thể/kỳ khảo sát |
| Chất lượng dữ liệu | Độ bao phủ log, khóa liên kết, timestamp, role lịch sử |
| Trạng thái | FLAG, UNKNOWN, ngoại lệ hợp lệ hoặc CONFIRMED |
| Bằng chứng | Log, chứng từ, email duyệt đã xác minh, hồ sơ kiểm tra quyền |
| Tác động/rủi ro | Rủi ro tài chính, vận hành, tuân thủ hoặc mất khả năng truy vết |
| Owner/decision | Chủ quy trình, IT, kiểm soát; quyết định và hạn xử lý |
| Yêu cầu và kiểm thử | Requirement ID, SIT/UAT ID, bằng chứng nghiệm thu |

### Chuyển phát hiện sang yêu cầu ERP

| Phát hiện | Yêu cầu TO-BE | Bài kiểm thử SIT/UAT |
|---|---|---|
| FND-P2P-01 — thiếu bằng chứng A trước O | **REQ-P2P-11:** chặn tạo hoặc release PO khi PR bắt buộc duyệt nhưng chưa được duyệt hợp lệ; chỉ miễn duyệt theo chính sách | PO thiếu A bị chặn; A hợp lệ cho phép; A sau O không hợp lệ; trường hợp miễn duyệt đúng loại, hạn mức, pháp nhân |
| FND-P2P-02 — nghi vấn SoD ở H | **REQ-SEC-12:** người phê duyệt chênh lệch phải có quyền và độc lập theo quy tắc; lưu actor và lịch sử ủy quyền | Người nhập invoice không thể tự duyệt H; người đủ quyền được duyệt; kiểm tra ủy quyền có hạn và audit |
| FND-P2P-03 — I trước R có thể hợp lệ | **REQ-AP-13:** tiếp nhận hóa đơn sớm, giữ ở trạng thái chờ; B chỉ được ghi khi đủ điều kiện đối chiếu | I trước R; R sau đó và M đạt; M không đạt cần H; B bị chặn khi thiếu R cần thiết |
| FND-INT-04 — retry có nguy cơ tạo trùng | **REQ-INT-14:** sử dụng khóa chống trùng/idempotency, theo dõi request và đối soát nguồn–đích | Gửi trùng source ID, mất phản hồi, timeout và retry; hệ thống không tạo hai giao dịch nghiệp vụ |

Mỗi phát hiện cần có chuỗi truy vết:

~~~text
Case & event log
    -> Phát hiện FND + bằng chứng xác minh
    -> Rủi ro và kiểm soát CTL
    -> Quyết định TO-BE + yêu cầu REQ
    -> Cấu hình / quyền / dữ liệu / giao diện
    -> SIT/UAT + kết quả chạy
    -> Biên bản nghiệm thu + chủ sở hữu vận hành
~~~

Một cảnh báo hoặc báo cáo mới **không tự thay thế kiểm soát bắt buộc**. Nếu yêu cầu là chặn ghi công nợ khi thiếu chứng từ, nghiệm thu phải kiểm tra hệ thống **thực sự chặn** giao dịch, không chỉ ghi nhận một thông báo sau khi B đã thực hiện.

## 11. Ảnh hưởng đến tích hợp, dữ liệu và cutover

### 11.1. Tích hợp giữa các phân hệ và hệ thống

Quy trình P2P có thể bắt đầu ở cổng yêu cầu mua, đi qua mua hàng, WMS/kho, AP và hệ thống thanh toán. Dữ liệu xuyên suốt cần:

- **ID liên kết ổn định** để nối PR–PO–GR–Invoice–Payment.
- **Nguồn dữ liệu chuẩn** cho từng trạng thái, có định nghĩa thời điểm phát sinh nghiệp vụ.
- Correlation ID, kết quả gửi/nhận và lịch sử lỗi để phân biệt retry với giao dịch mới.
- Quy tắc **chống trùng**, xử lý retry an toàn, hàng đợi lỗi và đối soát nguồn–đích.
- Log đủ để kiểm tra quyền, kết quả phê duyệt và khôi phục sau sự cố.

Nếu một sự kiện đã được hệ thống nguồn ghi nhận nhưng chưa đồng bộ tới ERP, bản đồ biến thể cần phân biệt **chậm tích hợp** với **bước thực tế chưa xảy ra**. Mỗi bên phải thống nhất cách đo thời gian từ mốc nghiệp vụ đến thời điểm cập nhật đích.

### 11.2. Chuyển dữ liệu và đối soát khi thay ERP

Trước cutover, cần phân loại các case đang:

- Chờ phê duyệt; duyệt một phần; được miễn duyệt có bằng chứng.
- Nhận hàng nhiều đợt; hóa đơn đến trước GR; còn chênh lệch M cần xử lý.
- Đã ghi công nợ nhưng chưa thanh toán; đang hủy hoặc điều chỉnh.
- Đang chờ tích hợp, có sự kiện retry hoặc chưa đối soát được nguồn–đích.

Khi nạp vào hệ thống mới, phải quyết định **cần mang trạng thái nào và chứng từ tham chiếu nào**, có cần lưu lịch sử phê duyệt trong ERP mới hay trong kho tra cứu chỉ đọc, và ai chịu trách nhiệm đối soát. Tiêu chí đối soát không chỉ là tổng số PO mà còn là **số dòng, trạng thái, số lượng, số dư, tiền tệ, pháp nhân, khóa liên kết và bằng chứng kiểm soát cần lưu**.

Các trường hợp còn mở chưa có dữ liệu sạch hoặc không rõ người phê duyệt phải có quyết định xử lý trước cutover. Không tự chuyển mọi hồ sơ thiếu log sang trạng thái “đã duyệt”.

### 11.3. Kiểm thử và hypercare

Sơ đồ biến thể AS-IS là nguồn chọn kịch bản SIT/UAT, nhưng **không phải bằng chứng hệ thống mới đã đạt**. Trước go-live, kiểm thử đường đi chuẩn, ngoại lệ hợp lệ, dữ liệu thiếu, sai quyền, tích hợp lỗi, retry, số dư và thao tác sau khóa kỳ. Sau go-live, đo lại biến thể, tỷ lệ FLAG/UNKNOWN và thời gian chờ để kiểm chứng hiệu quả thay đổi.

## 12. Những bẫy phân tích và giới hạn cần công bố

| Sai lầm | Vì sao nguy hiểm? | Cách tránh |
|---|---|---|
| Không thấy A nên kết luận bỏ duyệt | Có thể thiếu nguồn log hoặc có miễn duyệt hợp lệ | Xác minh quyền, nguồn phê duyệt và chính sách |
| Chỉ nhìn thứ tự tên bước, bỏ qua outcome | M xuất hiện dù kết quả không đạt | Phân tích trạng thái, ngưỡng, H và quyền |
| Bắt mọi trường hợp I trước R là sai | Hóa đơn có thể đến trước hàng | Kiểm tra điều kiện ghi B và quy tắc nghiệp vụ |
| Một PO được coi luôn là một case tuyến tính | Quan hệ nhiều GR/hóa đơn tạo thứ tự giả | Đổi đơn vị phân tích hoặc dùng mô hình nhiều đối tượng |
| Tính cả retry kỹ thuật như nghiệp vụ mới | Thổi phồng số bước và tỷ lệ làm lại | Tách technical events với business events |
| Dùng quyền hiện tại để đánh giá quá khứ | Người dùng có thể đã đổi vai trò/ủy quyền | Đối chiếu snapshot quyền theo thời điểm |
| Chỉ tính case đã hoàn tất | Case đang tắc không hiện trong thống kê | Báo riêng case mở, thời gian chờ và dữ liệu kiểm duyệt |
| Dùng số biến thể làm KPI chất lượng duy nhất | Nhiều biến thể có thể hoàn toàn hợp lệ | Gắn từng biến thể với rủi ro, kết quả và chủ quy trình |
| Xem process mining là bằng chứng gian lận | Thiếu ngữ cảnh và có thể sai do dữ liệu | Giữ quy trình xác minh, bảo vệ dữ liệu, không gán lỗi cá nhân chỉ từ log |
| Không nối phát hiện với yêu cầu và UAT | Vấn đề khảo sát không được sửa trong ERP mới | Gắn FND–CTL–REQ–UAT và owner xuyên dự án |

**Quyền riêng tư:** nhật ký có thể chứa dữ liệu nhân viên, đối tác và tài chính. Chỉ lấy trường cần cho mục tiêu được phê duyệt, hạn chế truy cập, mã hóa/ẩn danh phù hợp, giữ log truy cập và quản lý thời gian lưu giữ. Việc phân tích hiệu suất hoặc kiểm soát không cho phép suy diễn hành vi cá nhân từ dữ liệu thiếu.

## 13. Bài tập vận dụng

### Đề bài

Dựa trên 12 case, bốn biến thể và quy tắc CTL-01 đến CTL-06 ở bài này:

1. Tính tỷ lệ case V2, V3 và V4. Có thể cộng thành “tỷ lệ vi phạm kiểm soát” không?
2. P2P-009 không có PR_APPROVED trong log. Hãy nêu **ít nhất ba bằng chứng** cần kiểm tra.
3. P2P-007 có VARIANCE_APPROVED trước AP_POSTED. Vậy CTL-04 đã đạt chưa?
4. Một hóa đơn được ghi nhận trước hàng nhưng M và B đều sau R: có nhất thiết sai theo chính sách giả định không?
5. Một PO liên kết hai GR và ba hóa đơn: chọn case kiểu “một PO = một trace tuyến tính” có thể gây sai lệch gì?
6. Đề xuất **hai kịch bản UAT** kiểm tra phê duyệt/SoD và **một SIT** kiểm tra retry tích hợp.

### Tự đối chiếu

1. **V2: 3/12 = 25,0%; V3: 2/12 ≈ 16,7%; V4: 2/12 ≈ 16,7%.** Không thể cộng thành tỷ lệ vi phạm: V2 có thể là chênh lệch được duyệt, V3 chỉ thiếu bằng chứng A, V4 có thể là trình tự hợp lệ.
2. Kiểm tra **log cổng duyệt hoặc email có đối chiếu PR**, **quy tắc miễn duyệt/hạn mức**, **thời điểm PO và liên kết PR–PO**, **quyền/ủy quyền của người duyệt trong kỳ** và **độ bao phủ nguồn log**.
3. **Chưa.** Actor U40 nhập I và duyệt H; cần xem chính sách độc lập, quyền, ủy quyền và danh tính thật. Có H không đồng nghĩa H hợp lệ.
4. **Không nhất thiết.** Điều quan trọng là B không được ghi trước khi có dữ liệu GR cần thiết và M đạt hoặc chênh lệch đã được duyệt đúng.
5. Có thể nhân đôi sự kiện, tạo thứ tự ảo, nhầm thời gian chờ hoặc gán sai hóa đơn với phiếu nhận. Chọn case theo hóa đơn/dòng PO hoặc quan hệ nhiều đối tượng.
6. UAT: (a) thử tạo PO khi PR chưa duyệt và xác nhận hệ thống chặn; (b) thử người nhập hóa đơn tự duyệt H và xác nhận bị chặn đúng chính sách. SIT: gửi lại cùng source ID khi timeout và xác nhận chỉ một chứng từ nghiệp vụ được tạo, đồng thời log lưu đủ lần retry.

## 14. Checklist bàn giao cho nhóm thiết kế ERP

- [ ] Phạm vi quy trình, pháp nhân, địa điểm, loại giao dịch và kỳ khảo sát đã được chốt.
- [ ] Case ID và quan hệ giữa PR, PO, GR, Invoice, Payment được xác định đúng; các trường hợp nhiều–nhiều được xử lý.
- [ ] Event log có activity, event ID, thời gian, nguồn, actor, outcome và khóa liên kết cần thiết.
- [ ] Đã đo và công bố chất lượng dữ liệu, mức bao phủ log và những trường hợp UNKNOWN.
- [ ] Quy tắc chuẩn hóa activity và thứ tự sự kiện có phiên bản, người chịu trách nhiệm.
- [ ] Bảng biến thể đếm case duy nhất, nêu rõ mẫu số và có thể truy ngược về chứng từ.
- [ ] Chính sách/kiểm soát tham chiếu có người phê duyệt, phạm vi và ngày hiệu lực.
- [ ] Các FLAG được xác minh bằng chứng thực tế; không mặc định thiếu log đồng nghĩa thiếu kiểm soát.
- [ ] Đã kiểm tra điều kiện ngoại lệ, vai trò, SoD, kết quả đối chiếu và hành động sửa/hủy.
- [ ] Điểm yếu được xác nhận có chủ sở hữu, tác động, quyết định TO-BE, mã yêu cầu và ưu tiên.
- [ ] Kịch bản SIT/UAT bao gồm đường đi chuẩn, ngoại lệ, sai quyền, lỗi tích hợp và dữ liệu chuyển tiếp.
- [ ] Có phương án lưu log, đối soát và theo dõi biến thể sau go-live với bảo vệ dữ liệu phù hợp.

**Điểm cốt lõi:** Nhật ký thao tác giúp nhìn thấy **các đường đi thực tế** và gắn cờ **những kiểm soát có thể bị bỏ qua**. Chỉ khi đối chiếu quy tắc, dữ liệu gốc, người chịu trách nhiệm và bằng chứng ngoại lệ, nhóm triển khai mới có thể phân biệt đường đi hợp lệ với điểm yếu thực sự, từ đó thiết kế và kiểm thử ERP xuyên suốt một cách có thể chứng minh.
