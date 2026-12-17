# Quy định thời điểm ghi nhận, khóa kỳ và thay đổi trạng thái trong thiết kế quy trình đích ERP

## 1. Vì sao ba khái niệm này phải được thiết kế cùng nhau?

Trong dự án **ERP_IMPLEMENTATION**, doanh nghiệp không chỉ lựa chọn phần mềm và cấu hình các màn hình. Phạm vi triển khai bao gồm khảo sát chênh lệch, thiết kế quy trình, tích hợp, phân quyền, di chuyển và đối soát dữ liệu, kiểm thử liên phòng ban, nghiệm thu, chuyển đổi hệ thống và hỗ trợ vận hành. Khi vẽ quy trình đích (**to-be**), ba câu hỏi không thể tách rời là:

1. **Thời điểm nào một sự kiện nghiệp vụ được công nhận là đã xảy ra?** Ví dụ hàng đã đến kho, dịch vụ đã được chấp nhận, quyền kiểm soát hàng đã chuyển, ngân hàng đã thực trả.
2. **Khi nào và vào kỳ nào ERP ghi nhận tác động kế toán hoặc tồn kho?** Ngày chứng từ, ngày hạch toán, thời điểm hệ thống nhận dữ liệu và kỳ kế toán có thể khác nhau.
3. **Chứng từ đang ở trạng thái gì, ai được phép chuyển trạng thái, và điều gì xảy ra khi kỳ đã khóa?** Một chứng từ được tạo không đồng nghĩa đã duyệt; đã duyệt không đồng nghĩa đã ghi sổ; gửi lệnh thanh toán không đồng nghĩa tiền đã đi.

Ví dụ, kho thực nhận hàng lúc 22:40 ngày 30/06, hệ thống kho gửi phiếu đến ERP lúc 00:15 ngày 01/07, hóa đơn nhà cung cấp đến ngày 02/07. Nếu chỉ dùng ngày ERP nhận thông điệp, kỳ tháng 6 có nguy cơ thiếu hàng và khoản phải ghi nhận. Nếu cho người dùng tự sửa ngày sau khi kỳ đã khóa, lại có nguy cơ phá số liệu đã công bố. Nếu sửa trạng thái “Đã nhận” mà không có chứng từ đảo hợp lệ, hàng và công nợ có thể không còn đối soát được.

**Mục tiêu bài học:** người học có thể xây quy tắc ngày ghi nhận và khóa kỳ theo chứng từ, định nghĩa vòng đời trạng thái có điều kiện và quyền hạn, thiết kế xử lý giao dịch đến trễ/đảo/sửa, và chuyển các quyết định thành yêu cầu ERP, giao diện, migration, SIT/UAT, cutover và bàn giao vận hành có thể kiểm chứng.

> **Giới hạn:** các mốc ngày, ngưỡng và bút toán trong ví dụ là giả định học tập. Ngày ghi nhận doanh thu, chi phí, tài sản, công nợ và thuế trên thực tế phải theo chuẩn kế toán, quy định pháp luật, hợp đồng và chính sách đã được Finance Owner hoặc bộ phận chuyên trách xác nhận. Không coi logic ví dụ là quy tắc áp dụng mặc định cho mọi doanh nghiệp hay mọi ERP.

## 2. Phân biệt các loại thời điểm trong một giao dịch

Trước khi cấu hình, phải thống nhất **từ điển thời gian** để không có hai phòng ban gọi các ngày khác nhau bằng cùng một tên.

| Thuộc tính thời gian | Ý nghĩa nghiệp vụ | Ví dụ | Không được tự suy ra |
|---|---|---|---|
| **Event time – thời điểm sự kiện thực** | Khi hàng được nhận thực tế, dịch vụ hoàn thành, khách nhận hàng hoặc giao dịch ngân hàng hoàn tất. | Kho xác nhận nhận hàng **30/06 22:40**. | Chưa chắc cùng thời điểm hệ thống nhận hoặc ghi sổ. |
| **Source recorded time** | Khi hệ thống nguồn ghi sự kiện vào dữ liệu của mình. | WMS lưu nhận hàng **30/06 22:41**. | Chưa chắc bằng event time nếu nhập liệu muộn/offline. |
| **Integration sent/received time** | Khi thông điệp được gửi/nhận giữa hai hệ thống. | ERP nhận GR từ WMS **01/07 00:15**. | Không mặc nhiên dùng để quyết định kỳ kế toán. |
| **Document date – ngày trên chứng từ** | Ngày thể hiện trên hóa đơn, hợp đồng, phiếu hoặc chứng từ theo nghiệp vụ. | Hóa đơn có ngày **02/07**. | Không chứng minh hàng hoặc dịch vụ xảy ra đúng ngày đó. |
| **Posting/accounting date – ngày hạch toán** | Ngày nghiệp vụ được ghi vào sổ theo chính sách và cơ chế kỳ. | GR được hạch toán vào ngày **30/06** nếu đủ điều kiện và kỳ cho phép. | Không phải trường được sửa tùy ý để hợp báo cáo. |
| **Posting timestamp – lúc hệ thống thực sự ghi sổ** | Thời điểm xử lý ghi sổ và tạo dấu vết; thường cần giữ nguyên cho audit. | ERP xử lý posting **01/07 09:20**. | Không được ghi đè cho giống accounting date. |
| **Approval timestamp** | Lúc người có thẩm quyền chấp thuận chứng từ hoặc ngoại lệ. | Trưởng kho duyệt **01/07 08:30**. | Không tự tạo bằng chứng rằng hàng đã nhận ngày 01/07. |
| **Due date – ngày đến hạn** | Thời điểm nghĩa vụ cần thanh toán hoặc hoàn thành theo thỏa thuận. | Công nợ đến hạn **31/07**. | Không phải ngày ghi nhận công nợ. |
| **Value/settlement date** | Ngày giá trị hoặc quyết toán của giao dịch ngân hàng khi nguồn ngân hàng có cung cấp. | Ngân hàng ghi nợ ngày **10/07**. | Không đồng nhất với ngày tạo payment file. |
| **Period ID / fiscal year** | Kỳ ghi sổ sau khi quy chiếu ngày hạch toán theo lịch tài chính của pháp nhân. | **2027-06** của pháp nhân AP01. | Không phải tổ chức nào cũng dùng tháng dương lịch. |

**Nguyên tắc thiết kế:** lưu **ngày nghiệp vụ**, **ngày hạch toán**, **thời điểm hệ thống xử lý** và **mã kỳ** ở các thuộc tính thích hợp; không gộp thành một trường “Ngày” rồi dùng cho mọi quyết định. Với sự kiện tự động, cần lưu thêm **mã hệ thống nguồn, event ID và thời điểm nhận**.

### 2.1. Cài đặt múi giờ và ranh giới ngày

Với nhiều địa điểm, hệ thống có thể lưu timestamp dưới dạng UTC và hiển thị theo múi giờ người dùng. Quy tắc cut-off phải xác định **múi giờ nghiệp vụ của pháp nhân/kho** và lịch tài chính áp dụng. Ví dụ 23:50 ngày 30/06 theo giờ Việt Nam là một thời điểm khác với 23:50 UTC; lấy ngày theo máy chủ có thể chuyển nhầm kỳ.

Tối thiểu ghi rõ: **timezone chuẩn của giao dịch, định dạng timestamp có offset, cách quy đổi lịch kỳ, cách xử lý chứng từ không có giờ, thứ tự ưu tiên giữa event time được xác nhận và received time**. Không sửa timestamp gốc khi người dùng đổi múi giờ hiển thị.

### 2.2. Kỳ nghiệp vụ và kỳ kế toán không nhất thiết trùng

Một phiếu giao hàng có thể có ngày thực giao 30/06 nhưng đơn vị kho gửi dữ liệu ngày 01/07; báo cáo **vận hành giao hàng đúng hạn** dùng giờ thực giao, còn **sổ tài chính** dùng quy tắc ghi nhận và khóa kỳ đã duyệt. Tương tự, ngày đến hạn thanh toán không cho phép thay đổi kỳ ghi nhận hóa đơn. Các báo cáo phải công bố rõ **mốc đo** thay vì đặt tên chung “Ngày phát sinh”.

## 3. Sự kiện, chứng từ, phê duyệt và ghi sổ là những lớp khác nhau

Một quy trình thường có bốn lớp:

1. **Sự kiện thực tế:** nhận hàng, hoàn tất dịch vụ, giao hàng, nhận tiền; cần bằng chứng thực tế và người xác nhận phù hợp.
2. **Chứng từ nghiệp vụ:** PR, PO, GR, SES, invoice, delivery note, credit note, bank statement; có mã, phiên bản và liên kết nguồn.
3. **Kiểm soát và phê duyệt:** kiểm ngân sách, người duyệt, kiểm tra chất lượng, đối chiếu PO–GR–invoice, quyền thay đổi master data.
4. **Ghi nhận kế toán và đối soát:** tác động sổ kho, GR/IR, AP, AR, GL, tiền hoặc bút toán điều chỉnh tùy chính sách.

Không nên để một nút bấm mang nhiều ý nghĩa không được giải thích. Ví dụ thao tác **Approve** có thể chỉ cho phép chuyển chứng từ sang bước kế tiếp; thao tác **Post** có thể sinh bút toán; **Settle** có thể đối trừ một khoản mở; **Close** có thể chấm dứt việc tiếp nhận giao dịch mới. Đối tượng dữ liệu và điều kiện chuyển phải được ghi cụ thể theo edition/cấu hình ERP thực tế.

### 3.1. Những điều không đồng nghĩa

| Quan sát trong ERP | Có thể kết luận | Không được tự kết luận |
|---|---|---|
| PR **Approved** | Nhu cầu đã qua tuyến duyệt được thiết kế. | Hàng đã được đặt hoặc đã phát sinh công nợ. |
| PO **Released/Sent** | Đơn đã được phát hành theo workflow. | Nhà cung cấp đã giao đủ hoặc hóa đơn đã được chấp nhận. |
| GR **Received** | Có bản ghi nhận hàng/dịch vụ theo trạng thái cụ thể. | Hàng đã đạt QC nếu quy trình QC còn bước riêng. |
| Supplier invoice **Captured** | Thông tin hóa đơn đã được nhập/nhận. | Đã được matching, posted hoặc đủ điều kiện thanh toán. |
| Supplier invoice **Posted** | Có thể đã ghi sổ theo cơ chế hệ thống. | Đã thanh toán hay đã đối soát ngân hàng. |
| Payment file **Sent/Acknowledged** | Giao diện hoặc ngân hàng đã nhận lệnh. | Tiền đã được ngân hàng quyết toán và đối soát. |
| Period **Closed** | Chặn thao tác ghi sổ theo mức khóa và quyền được thiết kế. | Tất cả giao dịch đến trễ tự biến mất hoặc không cần xử lý. |

## 4. Thiết kế state machine cho chứng từ

**State machine (máy trạng thái)** mô tả các **trạng thái hợp lệ**, **sự kiện chuyển**, **điều kiện chặn (guards)**, **vai trò có quyền** và **tác động phát sinh**. Không chỉ là danh sách nhãn giao diện.

~~~mermaid
stateDiagram-v2
    [*] --> Draft
    Draft --> Submitted: Gửi phê duyệt
    Submitted --> Approved: Đạt tuyến duyệt
    Submitted --> Rejected: Không được duyệt
    Rejected --> Draft: Sửa theo phân quyền
    Approved --> ReadyToPost: Kiểm dữ liệu/quy tắc
    ReadyToPost --> Posted: Kỳ mở, quyền post, validation đạt
    ReadyToPost --> OnHold: Sai lệch / kỳ khóa / thiếu bằng chứng
    OnHold --> ReadyToPost: Khắc phục và phê duyệt lại
    Posted --> Reversed: Chứng từ đảo có liên kết
    Posted --> PartiallySettled: Thanh toán/đối trừ một phần
    PartiallySettled --> Settled: Hoàn tất đối trừ
    Posted --> Settled: Hoàn tất đối trừ
    Reversed --> [*]
    Settled --> [*]
~~~

Sơ đồ trên là **mô hình khái niệm cho giao dịch có ghi sổ**, không phải vòng đời bắt buộc của mọi chứng từ. PR và PO thường không đi tới “Settled” theo cùng nghĩa với AP; GR và invoice cũng có các nhánh đảo, trả hàng và khóa riêng. Khi mô hình hóa thực tế, cần tách **trạng thái workflow**, **trạng thái nhận hàng**, **trạng thái ghi sổ**, **trạng thái đối chiếu**, **trạng thái thanh toán** thành các chiều phù hợp để không tạo mâu thuẫn.

### 4.1. Cấu trúc quy tắc chuyển trạng thái

| Thành phần | Nội dung cần định nghĩa | Ví dụ |
|---|---|---|
| **Object** | Đối tượng chịu chuyển trạng thái. | Supplier invoice, PO line, payment instruction. |
| **From → To** | Trạng thái nguồn và đích hợp lệ. | Submitted → Approved. |
| **Trigger** | Hành động người dùng, message tích hợp hoặc tác vụ hệ thống. | Approval event, bank confirmation. |
| **Guard** | Điều kiện nghiệp vụ, dữ liệu, quyền và kỳ phải đạt. | Không trùng hóa đơn; đúng pháp nhân; kỳ mở; SoD hợp lệ. |
| **Actor/authority** | Ai được kích hoạt hoặc xác nhận, cách ủy quyền. | AP nhập; chủ ngân sách duyệt; người được ủy quyền post. |
| **Side effects** | Tồn kho, commitment, AP/AR, GL hoặc message phát sinh. | Posting invoice tạo AP item và tham chiếu GL. |
| **Failure behavior** | Khi điều kiện không đạt, trạng thái nào được giữ? | On hold, không post; lưu mã lỗi và owner. |
| **Audit** | Ai làm, khi nào, lý do, dữ liệu trước/sau, tham chiếu. | Transition ID, actor, timestamp, reason, approval ID. |
| **Compensation** | Khi đã post mà phải sửa, dùng đảo/bổ sung nào? | Reversal/credit note kèm tham chiếu gốc. |

### 4.2. Đừng “sửa trực tiếp” các trạng thái đã có hiệu lực kế toán

Một chứng từ **Draft** có thể sửa trong giới hạn; chứng từ **Approved** có thể phải trình duyệt lại nếu đổi dữ liệu trọng yếu; chứng từ **Posted** thông thường cần cơ chế **reversal, credit/debit adjustment hoặc bút toán bổ sung** theo chính sách, thay vì âm thầm ghi đè số và ngày. Nếu hủy/đảo, phải giữ **chứng từ gốc, lý do, người duyệt, số đảo và quan hệ kiểm toán**.

Một số ERP cho phép điều chỉnh có kiểm soát theo đối tượng; cách thực hiện cụ thể phải xác minh trên đúng sản phẩm, edition và chính sách kế toán. Nguyên tắc không đổi là **không làm mất lịch sử giao dịch đã dùng để đối soát hoặc báo cáo**.

## 5. Ma trận trạng thái theo quy trình xuyên suốt

### 5.1. Procure-to-Pay (P2P)

| Đối tượng | Trạng thái cần phân biệt | Quy tắc chuyển quan trọng | Liên hệ ghi nhận/kỳ |
|---|---|---|---|
| **Purchase Requisition (PR)** | Draft, submitted, approved, rejected, canceled | Không tự duyệt; hạn mức theo pháp nhân/cost center; sửa nội dung quan trọng có thể phải duyệt lại. | Có thể tạo commitment tùy thiết kế, nhưng chưa phải tự động tạo AP. |
| **Purchase Order (PO)** | Created, approved/released, partially received, fully received, closed, canceled | Chặn nhận vượt dung sai, giữ số lượng còn mở; sửa PO sau duyệt có kiểm soát. | PO có thể giữ ngân sách; không đánh đồng với nhận hàng hay hóa đơn. |
| **Goods Receipt / SES** | Pending, received/accepted, quality hold, returned, reversed | Ghi đúng thời điểm hàng/dịch vụ thực tế; phần đã nhận ròng phải đối chiếu được. | Có thể phát sinh tồn kho/chi phí và GR/IR theo quy tắc áp dụng. |
| **Supplier invoice** | Captured, matched/exception, posted, payment blocked, payable, canceled/adjusted | Matching PO–GR/SES–invoice, kiểm trùng, thuế, người có quyền và kỳ hạch toán. | Posting ghi nhận AP và các bút toán liên quan; chặn thanh toán có thể tồn tại sau posting. |
| **Payment instruction** | Proposed, approved, sent, acknowledged, settled, rejected/returned, reconciled | Phân nhiệm, đúng tài khoản đã xác minh, xử lý timeout và gửi lại an toàn. | Trạng thái gửi file chưa đủ để xác nhận giảm nghĩa vụ đã thực trả. |

Với **nhận từng phần**, trạng thái dòng PO cần dựa trên số **đặt còn hiệu lực − nhận ròng − phần đóng/hủy được phê duyệt** theo quy tắc sản phẩm; không nên cho người dùng tự sửa trường “còn mở”. Nếu nhận 60/100, phải còn theo dõi 40; hóa đơn 65 trong chính sách 3-way matching dung sai 0 phải phát hiện 5 chưa có bằng chứng nhận, dù PO đặt 100.

### 5.2. Order-to-Cash (O2C)

| Đối tượng | Trạng thái/sự kiện | Cần quyết định rõ |
|---|---|---|
| **Sales Order (SO)** | Tạo, duyệt hạn mức, giữ tồn, chờ giao, giao từng phần, đóng/hủy. | Lúc nào tạo commitment tồn, khi nào giải phóng reservation và tín dụng khi hủy. |
| **Picking/Delivery** | Chờ lấy, đã lấy, đã xuất, khách nhận, trả lại/đảo. | Thời điểm giảm tồn và bằng chứng chuyển quyền/điều kiện giao hàng theo hợp đồng. |
| **Customer invoice** | Nháp, phát hành, ghi sổ, điều chỉnh/credit, thanh toán một phần/đủ. | Điều kiện lập và ghi nhận doanh thu/AR được Finance Owner xác nhận; không suy tự động từ SO. |
| **Receipt/Bank** | Dự kiến, nhận thông báo, ngân hàng xác nhận, đối soát, bị trả lại. | Lúc nào ghi tiền, giảm AR và giải quyết khoản ngân hàng chưa rõ. |

**Trạng thái “đã giao cho hãng vận tải” không mặc nhiên đồng nghĩa ghi nhận doanh thu.** Cần dùng hợp đồng, điều kiện chuyển quyền kiểm soát và chính sách kế toán áp dụng. Thiết kế phải chỉ rõ chứng từ nào chứng minh sự kiện đó và cách xử lý phiếu xác nhận khách nhận đến muộn.

### 5.3. Kho, sản xuất và dịch vụ

Hàng **đã quét vật lý**, **đã post inventory transaction**, **đã qua kiểm tra chất lượng**, **đã khả dụng để bán** có thể là bốn trạng thái khác nhau. Với sản xuất, trạng thái lệnh **released/started/confirmed/technically completed/closed** có thể kéo theo tác động vật tư, WIP và giá thành khác nhau tùy thiết kế. Với dịch vụ, **thực hiện xong**, **được chủ dịch vụ nghiệm thu** và **đủ điều kiện lập hóa đơn** cần được phân biệt.

## 6. Thiết kế lịch tài chính và các mức khóa kỳ

Khóa kỳ không chỉ là một cờ **closed/open**. Thực tế có thể có nhiều lớp theo **pháp nhân, sổ kế toán, phân hệ, loại chứng từ, vai trò và giai đoạn chốt**.

| Mức minh họa | Ý nghĩa quản trị | Hành vi được phép/không được phép |
|---|---|---|
| **Open – kỳ đang mở** | Tiếp nhận giao dịch hợp lệ theo quyền và chính sách. | Được ghi sổ nếu validation đạt; vẫn không bỏ phê duyệt/SoD. |
| **Operational cut-off** | Ngừng nhập một số giao dịch vận hành để đối soát tại mốc chốt. | Có thể dừng nghiệp vụ nguồn hoặc buộc dùng hàng đợi xử lý muộn; không làm mất sự kiện thực tế. |
| **Subledger soft close** | Khóa mềm AP/AR/kho hoặc giới hạn loại giao dịch. | Một số người có thẩm quyền có thể xử lý ngoại lệ trong cửa sổ cho phép; có audit đầy đủ. |
| **GL close / hard close** | Hạn chế/chặn ghi sổ vào kỳ đã chốt và công bố. | Không cho người dùng thường ghi lùi kỳ; mọi điều chỉnh phải theo quy trình chính thức. |
| **Reopen by exception** | Mở lại có kiểm soát khi được phép và có phê duyệt hợp lệ. | Phải xác định phạm vi, lý do, khoảng thời gian, người thực hiện, báo cáo bị ảnh hưởng và tái khóa. |

**Tên gọi soft/hard close chỉ là ví dụ quản trị.** Mỗi ERP có cách mở/khóa period và phân quyền khác nhau; phải map sang khả năng sản phẩm cụ thể trong thiết kế. Một kỳ kế toán đã khóa không nhất thiết ngăn **tạo bản nháp** của giao dịch đến trễ; nhưng phải chặn **ghi sổ trái phép** vào kỳ đó.

### 6.1. Những quyết định cần ký trước khi cấu hình

- **Lịch kỳ theo pháp nhân và sổ:** tháng/quý/năm tài chính; kỳ đặc biệt hoặc kỳ điều chỉnh nếu có.
- **Cut-off nghiệp vụ:** thời gian cuối cùng được nhận giao dịch cho từng loại; giờ và múi giờ nào có hiệu lực?
- **Thứ tự khóa:** kho → mua hàng/GR-IR → AP/AR → đối soát ngân hàng → GL → báo cáo quản trị/tài chính, hoặc chuỗi phù hợp doanh nghiệp.
- **Ngày hiệu lực khóa:** khi nào thông báo người dùng, khi nào chỉ chặn một số vai trò, khi nào hoàn toàn không cho ghi lùi?
- **Ngoại lệ hợp lệ:** ai được phép đề nghị, ai phê duyệt, giới hạn vật chất, thời gian, dữ liệu và phương án bút toán.
- **Đóng kỳ lại:** kiểm soát xác nhận không còn tác vụ chạy dở, trạng thái báo cáo đã cập nhật và ghi dấu thời điểm hoàn tất.
- **Tích hợp sau khóa:** sự kiện cũ đến trễ được đưa vào exception queue hay chuyển sang kỳ mở kèm điều chỉnh được duyệt?
- **Phát hành báo cáo:** bản nào đã công bố, ai chịu trách nhiệm điều chỉnh/giải thích khi có thay đổi.

### 6.2. Không được mở kỳ để giải quyết tất cả lỗi

Nếu lỗi là **đơn vị tính sai, chứng từ thiếu, sai quyền người duyệt hoặc sự kiện trùng**, mở kỳ không xử lý nguyên nhân. Người có thẩm quyền phải xác nhận **tính đầy đủ của chứng từ**, **kỳ đúng theo chính sách**, **ảnh hưởng đối soát** và **cách sửa an toàn**, rồi mới xem xét mở kỳ hoặc ghi bút toán điều chỉnh hợp lệ.

## 7. Xử lý chứng từ đến trễ và yêu cầu ghi ngày trước

Khi sự kiện thực tế xảy ra ở kỳ trước nhưng dữ liệu đến ERP sau cut-off, không thể dùng một quy tắc “cứ lấy ngày nhận ERP” hoặc “cứ ghi lùi ngày nghiệp vụ” cho mọi loại. Quyết định phải dựa trên **bằng chứng sự kiện, chính sách ghi nhận, trạng thái kỳ, tính trọng yếu, khả năng ghi sổ và quyền phê duyệt**.

### 7.1. Ma trận xử lý theo thời điểm

| Tình huống | Việc không nên làm | Quy trình đích cần xác định |
|---|---|---|
| Hàng nhận cuối tháng, message WMS sang tháng sau | Tự coi nhận tháng sau hoặc tự sửa log ngày hệ thống. | Xác minh event time và chứng cứ nhận; theo chính sách quyết định kỳ ghi nhận/GR-IR, giữ source và received timestamp. |
| Hóa đơn ngày trước, nhận sau khóa kỳ | Tự dùng invoice date làm posting date bất chấp kỳ đóng. | Kiểm điều kiện ghi nhận, khoản cần dồn tích, mở kỳ/điều chỉnh theo đúng thẩm quyền hoặc post kỳ mở. |
| Hóa đơn đã post nhưng giá sai | Sửa trực tiếp chứng từ gốc mất lịch sử. | Credit/debit adjustment, đảo và ghi mới hoặc cơ chế điều chỉnh được ERP/chính sách hỗ trợ; giữ liên kết. |
| Khách trả hàng sau khi đã phát hành hóa đơn | Xóa giao hàng và hóa đơn đã ghi sổ. | Xác định thời điểm chấp nhận trả, chứng từ nhập trả, credit note và kỳ ghi nhận đúng chính sách. |
| Ngân hàng trả trạng thái muộn | Đánh dấu đã trả chỉ vì file được nhận. | Truy vấn theo payment ID, xác minh trạng thái thực và value date, đối soát sao kê. |
| Dữ liệu tích hợp tới nhiều lần | Nhân đôi sự kiện hoặc thay thế event ID để “đẩy cho qua”. | Idempotency theo khóa giao dịch, ghi log thử lại và phân luồng trùng/xung đột. |
| Kỳ trước đã chốt và công bố | Cho người dùng thường tự mở lại rồi post. | Áp dụng quy trình điều chỉnh/sửa sai theo kế toán và cấp có thẩm quyền, lưu hồ sơ ảnh hưởng báo cáo. |

### 7.2. Quy trình đề nghị điều chỉnh kỳ

~~~mermaid
flowchart TD
    A["Nhận chứng từ/sự kiện đến trễ"] --> B["Xác thực nguồn, event time, ngày chứng từ và liên kết"]
    B --> C{"Chứng từ hợp lệ và không trùng?"}
    C -->|Không| D["Đưa vào exception queue, trả chủ xử lý"]
    C -->|Có| E["Finance xác định kỳ ghi nhận theo chính sách"]
    E --> F{"Kỳ mục tiêu đang mở và vai trò có quyền?"}
    F -->|Có| G["Kiểm duyệt/matching, post theo quyền"]
    F -->|Không| H["Đánh giá khoản dồn tích, điều chỉnh hoặc đề nghị mở kỳ"]
    H --> I{"Đủ quyền và được phê duyệt hợp lệ?"}
    I -->|Không| J["Giữ hồ sơ, escalations và xử lý trong kỳ mở theo quyết định"]
    I -->|Có| K["Áp dụng phương án được duyệt, lưu log và ảnh hưởng báo cáo"]
    G --> L["Đối soát số dư, trạng thái và chứng từ liên quan"]
    K --> L
    J --> L
    L --> M["Đóng exception, cập nhật kỳ và audit"]
~~~

Đối với nhánh **chưa phê duyệt**, “đóng exception” ở cuối sơ đồ chỉ được thực hiện **sau khi có quyết định xử lý được phép và đối soát**, không phải vì giao dịch tự biến mất. Nếu vẫn chưa giải quyết, trạng thái phải là **Open/On hold** với owner và ngày theo dõi.

### 7.3. “Backdate” khác “sửa ngày sự kiện”

Một nghiệp vụ thực tế xảy ra 30/06 có thể được **hệ thống ghi vào ngày 01/07**; ghi đúng event time trong hồ sơ chứng từ là việc bảo toàn sự thật. **Backdate posting** là yêu cầu ghi sổ vào ngày/kỳ trước thời điểm hệ thống xử lý; việc này phải qua chính sách kỳ và phân quyền. Hai hành động khác nhau; không được dùng quyền ghi ngày chứng từ để lách khóa sổ.

## 8. Ví dụ xuyên kỳ: nhận hàng cuối tháng, hóa đơn đến tháng sau

### 8.1. Bộ dữ kiện minh họa thống nhất

Doanh nghiệp giả định **An Phát**, pháp nhân **AP01**, kho **K01**, giờ Việt Nam **UTC+07:00**. Chỉ xét dòng mua hàng không có thuế/chiết khấu và chưa trả tiền đến ngày 09/07/2027. Số dư đầu kỳ của giao dịch minh họa bằng 0. Theo lịch giả định:

- **Kỳ 06/2027** kết thúc nghiệp vụ lúc **23:59 ngày 30/06/2027**.
- **Khóa mềm AP/kho** dự kiến **18:00 ngày 02/07/2027**; **khóa kế toán cuối** dự kiến **18:00 ngày 05/07/2027**. Các mốc này là quy tắc nội bộ giả định, không phải quy định chung.
- Đơn mua **PO-701**: **100 chiếc HH-A × 200.000 VND = 20.000.000 VND**.
- **GR-701:** kho thực nhận **60 chiếc** đạt chất lượng lúc **22:40 ngày 30/06/2027**; WMS lưu lúc 22:41, ERP nhận event **01/07/2027 00:15** với ID **WMS-GR-701**.
- **IV-701:** hóa đơn đúng **60 chiếc = 12.000.000 VND**, đến AP ngày **02/07/2027**, chưa thanh toán.
- **GR-702:** 40 chiếc còn lại nhận thực tế **04/07/2027**; **IV-702** hợp lệ **40 chiếc = 8.000.000 VND** đến ngày **05/07/2027**, chưa thanh toán.
- **10/07/2027:** sau khi được phê duyệt và ngân hàng xác nhận, công ty trả **12.000.000 VND** cho IV-701; IV-702 chưa trả.

**Giả định kế toán cho mục này:** hàng tồn kho được ghi nhận khi đủ chứng cứ nhận hàng tại 30/06; hệ thống sử dụng **GR/IR** làm tài khoản trung gian ở thời điểm nhận và hóa đơn sau đó sẽ đối trừ GR/IR. Finance Owner xác nhận cơ chế này phù hợp tình huống. Không dùng số liệu ví dụ làm hướng dẫn thuế hoặc hạch toán bắt buộc ngoài phạm vi.

### 8.2. Bốn đồng hồ của GR-701

| Đồng hồ | Thời điểm | Vai trò |
|---|---|---|
| Hàng thực vào kho | **30/06/2027 22:40** | Căn cứ sự kiện kinh tế và tồn vật lý. |
| WMS ghi nguồn | **30/06/2027 22:41** | Bằng chứng từ hệ thống nguồn và event ID. |
| ERP nhận thông điệp | **01/07/2027 00:15** | Theo dõi độ trễ tích hợp; không tự đổi event time. |
| ERP xử lý/ghi sổ | Tại thời điểm workflow hợp lệ trong cửa sổ được phép | Có audit timestamp thực và accounting date được Finance phê duyệt. |

Nếu WMS gửi lại **WMS-GR-701** sau timeout, ERP phải giữ **một** lần nhận 60 chiếc, không thành 120. Nếu event time bị sửa trong thông điệp gửi lại cùng ID, cần phân luồng **xung đột dữ liệu**, không âm thầm ghi đè.

### 8.3. Kiểm soát số lượng và giá trị

| Chỉ số | Sau GR-701 (30/06) | Sau GR-702 (04/07) |
|---|---:|---:|
| Số lượng PO | 100 chiếc | 100 chiếc |
| Đã nhận ròng | 60 chiếc | 100 chiếc |
| Còn nhận | **40 chiếc** | **0 chiếc** |
| Giá trị hàng đã nhận trước thuế | **12.000.000 VND** | **20.000.000 VND** |
| Giá trị còn chưa nhận | **8.000.000 VND** | **0 VND** |
| Hóa đơn hợp lệ liên quan | IV-701: 12.000.000 (nhận ngày 02/07) | IV-701 + IV-702: 20.000.000 |

Tại **30/06 trước khi hóa đơn IV-701 đến**, doanh nghiệp phải phân biệt **giá trị hàng đã nhận 12.000.000** với **AP theo hóa đơn đã ghi sổ**; theo giả định ví dụ, giá trị nhận được phản ánh qua **GR/IR**. Đừng tạo hóa đơn “giả” để làm khớp số liệu. Sau khi hai hóa đơn được post hợp lệ, tổng AP đã hình thành là **20.000.000 VND**, trước các khoản thanh toán.

### 8.4. Dòng ghi nhận kế toán minh họa

| Sự kiện | Nợ | Có | Số tiền |
|---|---|---|---:|
| GR-701 được xử lý với accounting date thuộc kỳ 06 theo quy trình cho phép | Hàng tồn kho | GR/IR | **12.000.000 VND** |
| IV-701 hợp lệ, xử lý sau đó theo kỳ được phép | GR/IR | AP | **12.000.000 VND** |
| GR-702 thuộc kỳ 07 | Hàng tồn kho | GR/IR | **8.000.000 VND** |
| IV-702 hợp lệ thuộc kỳ được phép | GR/IR | AP | **8.000.000 VND** |
| Khoản thanh toán 10/07 được ngân hàng xác nhận và ghi nhận theo chính sách | AP | Tiền gửi ngân hàng | **12.000.000 VND** |

**Số kiểm soát cuối:** sau khi IV-701 và IV-702 được ghi nhận và khoản trả 12 triệu được hạch toán/đối soát, **tồn từ lô mua tăng 100 chiếc trị giá 20 triệu** (giả định chưa xuất bán), **GR/IR đã được đối trừ hết**, **AP còn mở 8.000.000 VND** và tiền chi lũy kế 12.000.000 VND. Quan hệ số dư đơn giản: **20.000.000 AP gốc − 12.000.000 đã trả = 8.000.000 còn phải trả**.

Nếu kỳ 06 được khóa cứng **trước khi GR-701 được xử lý**, không được tự đặt accounting date 30/06 để ghi sổ trái phép. Tài chính phải xác định phương án phù hợp: **dồn tích/điều chỉnh theo chính sách, mở kỳ có kiểm soát khi được phép, hoặc cách xử lý khác được chấp thuận**. Dù chọn cách nào, phải ghi rõ **tại thời điểm khóa đã có gì trên sổ**, tránh ghi trùng 12 triệu khi hóa đơn đến và giữ bằng chứng đối soát kỳ 06–07. Bảng bút toán là **đích mong muốn của nhánh được phép** chứ không khẳng định mọi ERP tự xử lý được như vậy.

### 8.5. Ai phê duyệt từng bước?

| Công việc | Chủ thể xác nhận | Giới hạn quyết định |
|---|---|---|
| Thời điểm thực nhận và số lượng GR-701 | Kho và người xác minh chứng từ; WMS cung cấp log. | Không tự quyết accounting period hoặc sửa nguồn không có chứng cứ. |
| Số liệu/kỳ nhận và GR/IR | Finance Owner và kế toán kho theo thẩm quyền; IT thiết kế rule. | Đảm bảo chính sách và cut-off, không mở kỳ theo yêu cầu miệng. |
| Đối chiếu IV-701/IV-702 | AP và chủ xử lý sai lệch. | Không tự tạo GR khống, không bỏ qua kiểm trùng. |
| Khóa kỳ và ngoại lệ | Người chịu trách nhiệm đóng kỳ được điều lệ ủy quyền, kiểm soát độc lập khi cần. | Chỉ xử lý trong kỳ/phạm vi và thời gian phê duyệt. |
| Tích hợp event/khôi phục | IT Integration và chủ WMS. | Không sửa ngày nghiệp vụ, không nhân bản GR, lưu log retry. |
| Thanh toán và đối soát | AP/ngân quỹ/người duyệt chi/ngân hàng theo quy chế. | Gửi lệnh chưa đủ để đánh dấu đã thực trả. |

## 9. Sự kiện đến trễ trong O2C và ghi nhận doanh thu

**Tình huống độc lập:** doanh nghiệp có đơn bán, hàng được giao cho nhà vận tải lúc 23:50 ngày 30/06, ERP nhận phiếu xuất từ WMS lúc 08:00 ngày 01/07 và khách xác nhận nhận vào ngày 01/07. Không thể chỉ từ những dữ kiện đó kết luận **doanh thu thuộc kỳ 06 hay 07**: cần xem điều khoản giao hàng, bằng chứng chuyển quyền kiểm soát, điều kiện nghiệm thu và chuẩn kế toán áp dụng.

Quy trình đích phải xác định:

| Câu hỏi | Dữ liệu và bằng chứng |
|---|---|
| Khi nào giảm tồn và ghi giá vốn? | Ngày xuất kho/điều kiện hàng hóa, chính sách ghi nhận và chứng từ kho đã được xác minh. |
| Khi nào phát hành hóa đơn? | Điều kiện hợp đồng và quy định hóa đơn áp dụng; không lấy ngày gửi dữ liệu làm mặc định. |
| Khi nào ghi doanh thu và AR? | Bằng chứng chuyển quyền/hoàn thành nghĩa vụ, chính sách kế toán do Finance phê duyệt. |
| Hàng trả lại sau khóa kỳ xử lý thế nào? | Chứng từ trả hàng, credit note hoặc điều chỉnh hợp lệ theo ngày/kỳ được xác định. |
| Trạng thái tích hợp WMS bị trễ có làm xuất hàng hai lần không? | Event ID, ngày sự kiện và cơ chế idempotency/đối soát. |

Nếu điều kiện doanh thu khác điều kiện giảm tồn, ERP phải hỗ trợ cách theo dõi giao dịch đang chuyển/chưa hoàn tất phù hợp. Không ép hai sự kiện thành một chỉ để đơn giản hóa báo cáo.

## 10. Tích hợp bất đồng bộ và bảo toàn trạng thái

ERP thường nhận sự kiện từ WMS, POS, cổng hóa đơn, ngân hàng hoặc hệ thống mua sắm. **Message được nhận không đồng nghĩa chuyển trạng thái thành công.** Thiết kế tích hợp cần quản lý trạng thái thông điệp và trạng thái nghiệp vụ riêng.

### 10.1. Các trạng thái cần tách

| Lớp | Trạng thái ví dụ | Câu hỏi giám sát |
|---|---|---|
| **Thông điệp tích hợp** | Created, queued, sent, received, rejected, retried, dead-lettered. | Thông điệp đã đến đâu? Có lỗi transport/schema? |
| **Chứng từ nghiệp vụ** | Received, matched, approved, posted, reversed. | Giao dịch kinh tế đã được xác nhận/ghi sổ chưa? |
| **Tác động tài chính** | Not posted, posted, partially settled, settled, reconciled. | Sổ và ngân hàng có khớp chưa? |

Ví dụ ngân hàng trả ACK “đã nhận file” chỉ chứng minh lớp **giao tiếp**, chưa chứng minh lệnh đã **settled**. Không cho phép phát lại một payment instruction vì timeout nếu chưa xác minh trạng thái gốc và khóa chống trùng.

### 10.2. Hợp đồng sự kiện tối thiểu

~~~text
event_id: WMS-GR-701
source_system: WMS-K01
business_object: goods_receipt
business_key: GR-701
legal_entity: AP01
warehouse: K01
event_time: 2027-06-30T22:40:00+07:00
source_recorded_time: 2027-06-30T22:41:00+07:00
received_at_erp: 2027-07-01T00:15:00+07:00
quantity: 60
uom: piece
po_reference: PO-701
event_version: 1
accounting_date: to_be_determined_by_policy_and_workflow
processing_status: received_not_yet_posted
~~~

Các tên trường trên là **thiết kế minh họa**, không phải API chuẩn của một ERP. Không nhét tài khoản ngân hàng thật hoặc bí mật truy cập vào payload minh họa. Phải chỉ rõ **event_id có tính bất biến và phạm vi duy nhất**, version/schema, cách sửa/đảo sự kiện, lỗi dữ liệu, retry và retention.

### 10.3. Kiểm soát trùng, sai thứ tự và backdated event

- **Retry cùng event ID và cùng nội dung:** xử lý idempotent, không tạo GR/bút toán lần hai.
- **Cùng event ID nhưng dữ liệu khác:** ghi conflict; không tự ghi đè giao dịch đã post.
- **Event đảo nhận hàng:** là sự kiện nghiệp vụ mới có tham chiếu GR gốc, không dùng retry để giảm số.
- **Event nhận sau khi khóa kỳ:** giữ event time và received time, áp dụng hàng đợi ngoại lệ/cơ chế posting date có phê duyệt.
- **Event đến sai thứ tự:** ví dụ invoice đến trước GR; giữ trạng thái cần xử lý theo chính sách, không sinh GR giả.
- **Tác vụ cuối cùng không rõ trạng thái:** tra cứu chứng từ theo correlation ID trước khi cho phép chạy lại.

**Đối soát** phải kiểm cả **số sự kiện duy nhất đã nhận**, **số sự kiện post hợp lệ**, **tổng số lượng/giá trị**, **số lỗi tồn** và **giao dịch đã đảo**. Đếm số dòng thông điệp không phản ánh số sự kiện kinh tế nếu có retry.

## 11. Phân quyền, phê duyệt và audit trail

Thiết kế một bảng quyền tối thiểu theo **hành động–đối tượng–trạng thái–pháp nhân–kỳ**:

| Hành động | Người thực hiện phù hợp | Kiểm soát bắt buộc |
|---|---|---|
| Tạo/sửa chứng từ Draft | Người được phân quyền nghiệp vụ. | Giới hạn trường, pháp nhân, kiểm số liệu và log thay đổi. |
| Duyệt PR/PO hoặc ngoại lệ giá | Người duyệt theo hạn mức; độc lập theo SoD. | Không tự duyệt; ghi người và thời gian. |
| Xác nhận GR/SES hoặc giao hàng | Kho/chủ dịch vụ có quyền. | Bằng chứng thực tế; không tự backdate không có kiểm tra. |
| Post invoice/journal | Người có quyền ghi sổ theo pháp nhân và kỳ. | Matching, kỳ mở hoặc quy trình ngoại lệ hợp lệ; audit. |
| Gỡ payment block | Chủ kiểm soát/ người được ủy quyền khác người tạo yêu cầu rủi ro. | Lý do, kiểm bằng chứng, không tự duyệt thay tài khoản ngân hàng. |
| Mở lại kỳ | Người có quyền đóng kỳ/Finance theo chính sách. | Phê duyệt cấp phù hợp, khoảng thời gian giới hạn, log và tái khóa. |
| Đảo chứng từ đã post | Người đủ quyền, sau phê duyệt phù hợp. | Reference gốc, lý do, thời điểm và bút toán đối ứng. |
| Chạy payment và xác nhận ngân hàng | AP/ngân quỹ/người duyệt chi tách biệt theo quy chế. | Mã lệnh duy nhất; không coi ACK là đã quyết toán. |

### 11.1. Mẫu nhật ký chuyển trạng thái

| Trường | Ví dụ |
|---|---|
| Transition ID | **TR-AP01-0142** |
| Business object / ID | **GR-701**, pháp nhân **AP01** |
| From → To | **Received → Posted** |
| Event / actor | Xác nhận GR đã hợp lệ; user được quyền post hoặc service được ủy quyền. |
| Event time | **30/06/2027 22:40 +07:00** |
| Action timestamp | Thời gian ERP thực hiện thao tác, không ghi đè event time. |
| Accounting date/period | Theo quy tắc Finance đã duyệt, kèm kỳ và quyền cho phép. |
| Control evidence | GR log WMS, PO-701, matching rule, approval ID. |
| Reason / change reference | Chứng từ đến ERP sau midnight, hồ sơ xử lý cut-off. |
| Outcome | Thành công / On hold / Rejected, mã lỗi, bút toán và người xử lý. |

Audit trail phải **bất biến ở mức phù hợp với chính sách và sản phẩm**, truy được từ sự kiện nguồn tới chứng từ ERP và bút toán đối ứng. Khi cấp quyền khẩn cấp (emergency access), cần giới hạn thời hạn và hậu kiểm; không dùng tài khoản dùng chung vô danh để sửa chứng từ hoặc mở kỳ.

## 12. Thiết kế cho nhiều pháp nhân, nhiều kho và nhiều sổ

Một tập đoàn có thể dùng chung ERP nhưng **AP01** và **AP02** có lịch đóng kỳ, người được quyền ghi sổ hoặc chính sách kiểm soát khác nhau. Đừng khóa toàn bộ các pháp nhân chỉ vì một pháp nhân đã hoàn tất tháng; cũng đừng cho phép user AP01 mở kỳ AP02 khi chưa được ủy quyền.

Những đặc điểm phải chốt:

1. **Company / ledger / book:** chứng từ thuộc pháp nhân nào; trạng thái khóa có theo sổ hoặc phân hệ riêng không?
2. **Kho liên pháp nhân:** nhận và xuất có hai sự kiện pháp lý riêng không; khi hàng đang vận chuyển cần báo cáo nào?
3. **Tỷ giá/tiền tệ:** ngày tỷ giá và thời điểm đánh giá lại theo Finance, không lấy ngày hệ thống chạy job làm mặc định nếu sai chính sách.
4. **Thuế/địa phương hóa:** ngày hóa đơn, sự kiện giao nhận, kỳ khai thuế và cách sửa sai theo quy định áp dụng có thể khác nhau.
5. **Consolidation:** số liệu từng pháp nhân đã khóa hay chỉ tập đoàn khóa; giao dịch nội bộ lệch thời điểm cần cơ chế đối soát và điều chỉnh hợp lệ.

Ví dụ bán hàng liên công ty với hàng đi đường qua ranh giới 30/06 có thể làm hai bên ghi nhận lệch kỳ. Phải đối chiếu **phải thu–phải trả liên công ty và hàng đang chuyển**, xác định bản chất giao dịch theo điều khoản chuyển quyền, không điều chỉnh bằng cách tự chuyển ngày chứng từ hai bên cho giống nhau.

## 13. Đặc tả quy trình đích: mẫu Business Rule Register

Không nên chỉ dừng ở lưu đồ. Mỗi quyết định về thời gian, khóa kỳ và trạng thái cần trở thành **quy tắc có mã và tiêu chí kiểm thử**.

| ID | Quy tắc cần thiết kế | Chủ sở hữu | Bằng chứng UAT/SIT |
|---|---|---|---|
| **BR-TIME-01** | Lưu event time, source recorded time, ERP received time và posting timestamp tách biệt theo giao diện. | IT Integration + chủ quy trình. | Event tháng 6 nhận tháng 7 không bị mất dấu thời gian gốc. |
| **BR-TIME-02** | Kỳ hạch toán xác định từ accounting date theo lịch pháp nhân và chính sách được duyệt. | Finance Owner. | Ngày 30/06 và 01/07 map đúng kỳ, đúng timezone. |
| **BR-STATE-01** | Chứng từ chỉ chuyển trạng thái qua transition hợp lệ, role đúng, đủ guard. | Chủ quy trình + IT Security. | Negative test người không quyền không thể approve/post. |
| **BR-STATE-02** | Không chỉnh âm thầm chứng từ Posted; sửa bằng quy trình đảo/điều chỉnh có tham chiếu. | Finance + kiểm soát. | Đảo invoice/GR theo điều kiện, audit và bút toán đúng. |
| **BR-PERIOD-01** | Kỳ hard-closed chặn posting trái quyền; trường hợp đặc biệt cần quyết định có log. | Finance / Closing Manager. | Thử user thường và user có quyền ngoại lệ. |
| **BR-PERIOD-02** | Chứng từ đến muộn được giữ trong exception queue cho đến khi xử lý/điều chỉnh được duyệt. | AP/kho + Finance. | GR-701 đến 01/07, tracking không mất trạng thái. |
| **BR-INT-01** | Retry cùng event ID không tạo thêm giao dịch kinh tế. | Integration Lead. | Gửi lại WMS-GR-701 hai lần, tổng nhận vẫn 60. |
| **BR-INT-02** | Event thay đổi dữ liệu trên cùng khóa bị phân luồng conflict. | Integration + Data Owner. | Cùng ID đổi quantity 60 → 65 không tự ghi đè. |
| **BR-PAY-01** | Bank ACK không đủ để chuyển sang trạng thái Settled/Reconciled. | Ngân quỹ + Finance. | Lệnh nhận ACK, sau đó bị từ chối vẫn còn nghĩa vụ. |
| **BR-CLOSE-01** | Chỉ khóa kỳ khi có checklist chứng từ, đối soát, lỗi và người phê duyệt. | Finance / PMO. | Báo cáo open items, GR/IR, AP/AR, GL; biên bản khóa. |

### 13.1. Ví dụ định nghĩa quy tắc ở dạng đặc tả

~~~text
RULE_ID: BR-PERIOD-01
OBJECT: journal / GR / invoice according to approved mapping
TRIGGER: Post document
INPUTS: legal_entity, posting_date, fiscal_period, user_role, approvals
PRECONDITIONS:
  - source document valid and not duplicated
  - period exists for legal entity / ledger / document type
  - actor has posting permission
  - required approvals and matching checks are complete
IF period is open:
  - allow normal posting only when all checks pass
IF period is closed:
  - reject normal posting
  - offer approved correction/reopen workflow where permitted
AUDIT:
  - original event time, processing timestamp, accounting date
  - document ID, role/actor, approval, reason, outcome
ACCEPTANCE:
  - ordinary user cannot post to closed period
  - no silent mutation of previously posted entry
  - approved exceptional path is logged and reconciled
~~~

Đây là **đặc tả nghiệp vụ mẫu**, không phải code/API chạy trên bất kỳ ERP nào. Sản phẩm có thể không hỗ trợ mọi loại chứng từ hoặc mọi kiểu khóa như mẫu; trong fit-gap phải ghi **standard/configuration/extension/external** và chứng minh cách triển khai được chọn.

## 14. Quy trình workshop và deliverable triển khai

### 14.1. Workshop với đúng người

| Nhóm tham gia | Quyết định họ phải đưa ra |
|---|---|
| Chủ quy trình mua/kho/bán hàng/dịch vụ | Thời điểm nghiệp vụ có hiệu lực, bằng chứng nhận/giao/hoàn thành và ngoại lệ. |
| Finance, AP/AR, GL, ngân quỹ | Recognition policy, accounting date, lịch kỳ, dồn tích, điều chỉnh, đối soát và kỳ báo cáo. |
| IT/Integration/WMS/bank interface | Event schema, timezone, idempotency, error queue, timestamps và trạng thái xác nhận. |
| Security/Control/Internal Audit | Vai trò, SoD, audit trail, quyền mở kỳ, truy cập khẩn cấp và hậu kiểm. |
| PMO/Test Lead/Change Lead | Baseline, test scripts, training/SOP, điều kiện nghiệm thu và readiness. |
| Đối tác triển khai | Khả năng phiên bản ERP, cấu hình, gap, thiết kế chi tiết và bằng chứng test. |

### 14.2. Bộ đầu ra tối thiểu

1. **To-be BPMN/swimlane** cho quy trình trọng yếu, thể hiện điểm chặn, ai quyết định, sự kiện/tài liệu vào và ra.
2. **State transition matrix**: trạng thái nguồn–đích, trigger, guard, role, side effect, exception và audit.
3. **Business Rule Register** cho ngày, kỳ, khóa, đảo, approval và tác động báo cáo.
4. **Calendar & Close Policy** theo pháp nhân, sổ, phân hệ, cutoff, soft/hard close, kỳ điều chỉnh và quyền ngoại lệ.
5. **Integration Contract**: event ID, source time, received time, correlation, retry, ordering, status/error và reconciliation.
6. **Posting & Reconciliation Mapping**: nguồn chứng từ, bút toán kế toán theo chính sách, GR/IR/AP/AR/cash, mốc đối soát.
7. **Role/SoD Matrix** và danh sách phê duyệt bắt buộc, ủy quyền và review khẩn cấp.
8. **Test Traceability** từ requirement → thiết kế → SIT → UAT → migration/cutover → operational acceptance.

**Điểm ký duyệt:** chủ nghiệp vụ xác nhận sự kiện và quy trình; Finance Owner xác nhận ghi nhận/khóa kỳ; IT/Security xác nhận khả năng triển khai/kiểm soát; cấp Design Authority hoặc Ban chỉ đạo được ủy quyền chốt khác biệt xuyên phòng ban. Đối tác có trách nhiệm trình phương án và chứng cứ, không tự phê duyệt thay chủ quy trình.

## 15. Kịch bản SIT/UAT phải có cả sai lệch và thao tác bị cấm

| Test ID | Tình huống đầu vào | Kết quả kỳ vọng | Bằng chứng cần giữ |
|---|---|---|---|
| **TC-TM-01** | GR xảy ra 30/06 22:40, ERP nhận 01/07 00:15; kỳ còn cho xử lý được duyệt. | Giữ hai thời điểm; accounting date theo chính sách; đúng 60 chiếc/12 triệu. | Source log, ERP timestamp, posting, reconciliation. |
| **TC-TM-02** | Cùng event WMS-GR-701 gửi hai lần. | Chỉ một sự kiện nhận 60, không phát sinh hai GR hoặc hai bút toán. | Event log, idempotency record, stock/GL tổng. |
| **TC-TM-03** | Retry cùng event ID nhưng quantity khác. | Đưa vào conflict, không sửa GR đã post. | Exception queue và notification owner. |
| **TC-PER-01** | User thường post chứng từ vào kỳ đã hard close. | Chặn thao tác, giữ chứng từ hợp lệ ở trạng thái thích hợp, lưu lý do. | Log deny và trạng thái kỳ/chứng từ. |
| **TC-PER-02** | Người đủ quyền đề nghị reopen có lý do; thiếu phê duyệt. | Không mở kỳ; escalations theo quy chế. | Approval trail và log kỳ. |
| **TC-PER-03** | Trường hợp reopen đã được phép, có bút toán hợp lệ và tái khóa. | Có giới hạn quyền/thời gian; đối soát báo cáo trước–sau, tái khóa đúng. | Quyết định, nhật ký, reconciliation, report version. |
| **TC-AP-01** | PO 100, GR 60, invoice 65, dung sai lượng 0. | 5 chiếc chưa đủ điều kiện; không được tự ghi GR khống hoặc trả tiền vượt. | Matching exception, approval/hold. |
| **TC-AP-02** | Invoice posted sai cần điều chỉnh. | Tạo đảo/credit/adjustment hợp lệ liên kết chứng từ gốc. | Original, reversal, audit, GL. |
| **TC-AR-01** | Giao cuối tháng, hóa đơn sau kỳ; điều kiện chuyển quyền chưa được chứng minh. | Không tự kết luận doanh thu theo received timestamp; yêu cầu bằng chứng và Finance decision. | Hợp đồng, delivery/acceptance, rule. |
| **TC-PAY-01** | Payment file ACK rồi bị từ chối. | Không gắn trạng thái Settled/Reconciled; nghĩa vụ còn mở/được điều chỉnh hợp lệ. | Bank response, AP status, reconcile. |
| **TC-SEC-01** | Người tạo chứng từ cố tự duyệt và mở kỳ. | Bị từ chối nếu vi phạm SoD/quyền; có audit. | Role matrix, negative test, log. |
| **TC-CUT-01** | Chuyển dữ liệu open GR/IR và AP qua cutover, chứng từ cũ đến lại. | Không nhập trùng; số dư nguồn–đích bằng nhau theo tiêu chí, lịch sử ngày/kỳ không mất. | Migration log, reconciliation pack. |

SIT chứng minh hệ thống và giao diện vận hành theo thiết kế; **UAT xác nhận quy trình nghiệp vụ và ngoại lệ** theo yêu cầu đã duyệt. Một ca UAT happy path đạt không thay thế kiểm thử dữ liệu đến trễ, quyền mở kỳ hoặc kiểm soát giao dịch ngân hàng.

## 16. Migration, cutover và xử lý giao dịch đang mở

Khi chuyển từ hệ thống cũ sang ERP mới, cần quyết định **hệ thống nào chịu trách nhiệm ghi sổ theo từng khoảng thời gian**. Nếu không, cùng một GR có thể ở hệ cũ nhưng hóa đơn nằm ở ERP mới; giao diện cũ tiếp tục gửi làm ghi nhận hai lần.

### 16.1. Các đối tượng cần cut-off rõ

| Đối tượng mở | Cần di chuyển/đối soát | Quy tắc thời gian và trạng thái |
|---|---|---|
| **Open PO** | Dòng còn nhận/còn hóa đơn, PO đã đóng/hủy một phần. | Không nạp lại phần đã nhận hoặc làm mất link PR–PO. |
| **GR/IR open** | Nhận hàng chưa có hóa đơn hoặc chênh lệch cần xử lý. | Giữ ngày nhận thực, kỳ nguồn, giá trị và đối tượng nhận hóa đơn tiếp. |
| **AP/AR open items** | Công nợ theo chứng từ, pháp nhân, tiền tệ, hạn trả, đã đối trừ từng phần. | Không đặt toàn bộ vào ngày cutover như nghiệp vụ phát sinh mới nếu sai bản chất. |
| **Goods in transit** | Giao/nhận qua ranh giới, chứng từ đang chờ đối tác xác nhận. | Có event time, chủ sở hữu theo hợp đồng, không nhân đôi tồn. |
| **Payment in transit** | Lệnh đã gửi nhưng chưa xác định quyết toán. | Không gửi lại mù; tra cứu trạng thái gốc và so ngân hàng. |
| **Bút toán điều chỉnh và close status** | Các bút toán pending, tài khoản đối soát, báo cáo đã công bố. | Giữ kỳ nguồn/đích, kiểm phương án tiếp quản và cách điều chỉnh hợp lệ. |

### 16.2. Cutover runbook phải trả lời

- **T-1:** lúc nào hệ cũ dừng tạo giao dịch mới, ai có quyền tạo ngoại lệ và các hệ thống nguồn đồng bộ được đến mốc nào?
- **T0:** snapshot số dư và chứng từ mở được lấy lúc nào, theo timezone và lịch pháp nhân nào; ai ký?
- **Sau nạp:** khi nào mở giao dịch trên ERP mới, làm sao phân biệt sự kiện cũ đến muộn với nghiệp vụ mới?
- **Rollback:** khi rollback, system of record đổi lại như thế nào để không mất event hoặc xử lý trùng; ai có quyền ra lệnh?
- **Hypercare:** ai xử lý GR/AR/AP/payment pending, exception queue và đối soát kỳ đầu; thời hạn và escalation?

Đối với số dư tài chính, phải so **tổng sổ chi tiết theo pháp nhân, chứng từ, tiền tệ, tài khoản, số dư mở và GL** theo tiêu chí đã duyệt, không chỉ đối chiếu số lượng record import. Chênh lệch chưa giải trình có thể là điều kiện **no-go** theo mức trọng yếu do cấp có thẩm quyền xác nhận.

## 17. Chỉ số hậu triển khai để theo dõi chất lượng quy trình

| Chỉ số | Định nghĩa gợi ý | Lưu ý khi diễn giải |
|---|---|---|
| **Late-event rate** | Số event nghiệp vụ được ERP nhận sau cut-off / tổng event thuộc kỳ đang kiểm tra. | Phân nhóm theo hệ thống nguồn, loại sự kiện và timezone. |
| **Event-to-posting latency** | Thời gian từ event time hợp lệ đến posting timestamp. | Tách chậm dữ liệu nguồn, approval, matching và khóa kỳ. |
| **Period-close duration** | Từ mốc bắt đầu close tới sign-off hoàn tất cho từng pháp nhân/sổ. | Định nghĩa rõ có bao gồm điều chỉnh và các bước đối soát không. |
| **Reopen count** | Số lần mở lại kỳ và số chứng từ/bút toán liên quan. | Không đánh đồng mở lại có phép với thao tác vượt quyền. |
| **Late-adjustment value** | Giá trị điều chỉnh liên quan kỳ đã khóa/công bố. | Xem nguyên nhân và mức trọng yếu, không chỉ tổng tiền. |
| **Invalid state transitions** | Số thao tác chuyển trạng thái bị từ chối đúng quy tắc hoặc sai thiết kế. | Phân biệt kiểm soát ngăn lỗi thành công và cấu hình làm người dùng bị chặn nhầm. |
| **Idempotency exception rate** | Số event trùng/xung đột được xử lý hoặc còn mở. | Phân biệt message retry hợp lệ với nghiệp vụ bị nhân đôi. |
| **Reconciliation breaks** | Số và giá trị chênh lệch nguồn–đích, subledger–GL hoặc ngân hàng. | Có owner, tuổi nợ và mức trọng yếu cho từng khoản. |

Trước go-live, chốt **baseline, mốc thời gian, timezone, định nghĩa mẫu số, ngưỡng cảnh báo và chủ sở hữu**. Một tỷ lệ late-event giảm vì tự đổi event time thành received time là cải thiện **giả**, không phải tiến bộ vận hành.

## 18. Bài thực hành: nhận hàng muộn qua kỳ và lệnh thanh toán không rõ trạng thái

### 18.1. Đề bài

Doanh nghiệp giả định **Minh Sơn**, pháp nhân **MS01**, kho **K02**, giờ Việt Nam. Quy trình được mô tả:

- Kỳ **08/2027** kết thúc lúc **23:59 ngày 31/08/2027**; **hard close** lúc **18:00 ngày 03/09/2027**.
- PO **PO-MS-08** mua **80 chiếc B × 150.000 VND = 12.000.000 VND**, thuế và các phụ phí giả định bằng 0.
- Kho nhận **50 chiếc** lúc **31/08/2027 23:45**, WMS ghi event **EV-MS-501** cùng ngày, nhưng ERP chỉ nhận ngày **01/09/2027 00:20**.
- Hóa đơn **INV-MS-501** của 50 chiếc đến ngày **02/09/2027**, chưa thanh toán.
- Ngày **04/09/2027**, một nhân viên phát hiện thiếu bút toán GR của 50 chiếc và đề nghị “cho phép sửa ngày post về 31/08” dù kỳ đã hard close; chưa có phê duyệt.
- Tới ngày **08/09/2027**, sau khi hóa đơn được xử lý hợp lệ, AP đề xuất chi **7.500.000 VND**; ngân hàng chỉ trả ACK nhận lệnh, sau đó timeout, chưa có sao kê xác nhận.

Yêu cầu người học:

1. Lập **bảng ba thời điểm** (event time, received time, accounting/posting) cho GR; xác định thông tin nào không được ghi đè.
2. Tính **số lượng còn nhận, giá trị hàng đã nhận, giá trị còn nhận và giá trị hóa đơn đủ điều kiện**.
3. Đề xuất **state transition và guard** cho GR, invoice và payment; nêu hai thao tác phải chặn.
4. Xử lý yêu cầu post lùi khi kỳ hard close: ai phải đánh giá, những phương án hợp lệ nào có thể được xem xét và cần bằng chứng gì?
5. Giải thích vì sao ACK và timeout không chứng minh đã trả tiền; nêu quy trình tra cứu/tránh phát lệnh trùng.
6. Viết tối thiểu bốn test case SIT/UAT và hai số kiểm soát đối soát cần lưu trước khi đóng kỳ.

### 18.2. Gợi ý tự đối chiếu

**Số lượng còn nhận = 80 − 50 = 30 chiếc.** **Giá trị hàng đã nhận = 50 × 150.000 = 7.500.000 VND**, **còn nhận = 30 × 150.000 = 4.500.000 VND**, giá trị đủ điều kiện đối chiếu hóa đơn ở điểm nhận này là **7.500.000 VND** nếu chưa có hóa đơn hợp lệ khác. Tồn và khoản liên quan GR có thể cần ghi nhận ở kỳ 08 theo chính sách đã được xác nhận, nhưng **người dùng không được tự post vào kỳ hard-close ngày 04/09**.

Phải giữ **event time 31/08 23:45**, **ERP received 01/09 00:20** và **posting timestamp thực tế** riêng; accounting date do Finance xác định theo chuẩn/kỳ và cơ chế được phép. Khi hard close, yêu cầu cần qua kiểm soát: xác thực GR nguồn, chưa post/trùng, ảnh hưởng tồn và GR/IR, số dư và báo cáo kỳ 08; đánh giá **điều chỉnh hợp lệ, cách ghi ở kỳ mở hoặc reopen đúng cấp nếu được phép**, ghi lịch sử quyết định và tái đối soát.

Giá trị **7.500.000 VND** của lệnh thanh toán mới ở trạng thái **sent/acknowledged**, chưa được xác nhận **settled/reconciled**. Trước khi gửi lại, tra cứu **payment ID và trạng thái thực**, so với phản hồi/sao kê ngân hàng, dùng khóa chống trùng; nếu đã quyết toán thì đối soát đúng một lần, nếu bị từ chối mới xử lý phát lại có kiểm soát theo quy chế.

Các test có thể gồm: **event đến chậm nhưng giữ event time**, **retry cùng event ID không tạo GR thứ hai**, **user thường không được post kỳ đóng**, **reopen có và không có phê duyệt**, **invoice trước/sau GR với matching**, **ACK rồi timeout không tự chuyển sang Settled**. Số kiểm soát cần giữ: **80 đặt / 50 nhận / 30 còn mở**; **7.500.000 giá trị hàng đã nhận / 4.500.000 chưa nhận**; cùng đối soát GR/IR/AP theo kỳ, trạng thái thanh toán và số event duy nhất.

## 19. Checklist ký duyệt quy trình đích

- [ ] Đã phân biệt **event time**, source recorded time, ERP received time, document date, accounting date, posting timestamp, due date và period ID.
- [ ] Đã chốt timezone, lịch tài chính và quy tắc ngày nghiệp vụ theo pháp nhân, kho và hệ thống nguồn.
- [ ] Các sự kiện làm phát sinh tác động tồn, doanh thu, chi phí, AP/AR/GL/tiền có **Finance Owner xác nhận** theo chính sách áp dụng.
- [ ] Có **state transition matrix** cho các chứng từ trọng yếu, ghi from/to, trigger, guard, role, side effect, lỗi và audit.
- [ ] Đã phân biệt rõ **Draft, Approved, Posted, On hold, Settled, Reconciled, Reversed/Adjusted** theo ngữ nghĩa từng đối tượng.
- [ ] Không cho sửa âm thầm chứng từ đã post; đảo/điều chỉnh có tham chiếu và chứng cứ phê duyệt.
- [ ] Lịch cut-off, soft/hard close, khóa phân hệ/GL, kỳ điều chỉnh, điều kiện reopen và trách nhiệm tái khóa được ghi bằng văn bản.
- [ ] Chứng từ đến trễ được đưa qua quy tắc xác thực, matching, exception workflow và quyết định kỳ, không tự chọn received time.
- [ ] Tích hợp có định danh sự kiện, retry an toàn, phát hiện xung đột, timestamp, đối soát và giám sát sự kiện chưa post.
- [ ] Phân quyền/SoD được kiểm chứng cho phê duyệt, posting, gỡ block, đảo, mở kỳ và thanh toán.
- [ ] Có xử lý khác biệt nhiều pháp nhân, nhiều sổ, ngoại tệ, hàng đang vận chuyển và giao dịch nội bộ khi áp dụng.
- [ ] Requirement và Business Rule có mã; liên kết đến thiết kế, cấu hình, tài liệu tích hợp, SIT/UAT, migration và cutover.
- [ ] Kịch bản test bao phủ **qua ranh giới kỳ, đến trễ, kỳ đã khóa, duplicate, failed transition, reversal, timeout ngân hàng**.
- [ ] Đã chốt chỉ số đối soát, đầu mối xử lý tồn đọng, tiêu chí chặn go-live và kế hoạch hypercare kỳ đầu.
- [ ] Các điều kiện pháp lý/kế toán còn chưa xác định được nêu **cần Finance/Legal xác nhận**, không được suy đoán thành quy tắc chuẩn.

**Kết luận:** trong thiết kế quy trình đích ERP, **thời điểm thực của nghiệp vụ**, **ngày/kỳ ghi sổ** và **trạng thái chứng từ** là ba lớp có quan hệ nhưng không được đồng nhất. Thiết kế tốt phải định nghĩa sự kiện nào có hiệu lực, kỳ nào nhận tác động, điều kiện nào cho phép chuyển trạng thái và ai có quyền xử lý ngoại lệ. Khi kết hợp lịch khóa kỳ, nhật ký kiểm toán, cơ chế đảo/điều chỉnh, tích hợp idempotent và đối soát xuyên hệ thống, doanh nghiệp có thể triển khai và nghiệm thu một quy trình **vừa đúng nghiệp vụ, vừa truy vết được và vận hành an toàn sau go-live**.
