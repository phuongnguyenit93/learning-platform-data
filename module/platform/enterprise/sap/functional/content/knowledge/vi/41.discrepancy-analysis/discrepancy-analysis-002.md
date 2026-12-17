# Đọc message cùng thông tin bổ sung trước khi thay đổi dữ liệu

## 1. Mục tiêu: chẩn đoán dựa trên bằng chứng, không sửa theo phỏng đoán

Trong SAP, một thông báo (*message*) như **“Không thể ghi sổ”**, **“Số lượng vượt mức cho phép”** hoặc **“Không tìm thấy tài khoản”** thường chỉ là phần dễ thấy nhất của một vấn đề. Muốn xác định nguyên nhân, chuyên viên Functional phải đọc **message đầy đủ**, thông tin bổ sung (*long text*, *technical details*, *application log*), dữ liệu và chứng từ **đúng ngữ cảnh nghiệp vụ** trước khi thay đổi material master, business partner, cấu hình, chứng từ hoặc ngày ghi sổ.

Đây là bài thuộc chương **Chẩn đoán sai lệch** của mô-đun **SAP_FUNCTIONAL**: cấu hình và kiểm chứng quy trình SAP về tài chính, kiểm soát chi phí, mua hàng, bán hàng, sản xuất và logistics; đối chiếu dữ liệu chủ, chứng từ và bút toán giữa các phân hệ để tìm sai lệch. Đối tượng của bài không chỉ là lỗi phần mềm mà còn là **thông báo nghiệp vụ hợp lệ** khi hệ thống ngăn giao dịch không đủ điều kiện.

Sau bài học, người học có thể:

1. Nhận diện **message type, message class/ID, message number, tham số động, long text** và nguồn phát thông báo.
2. Đọc thông tin phụ từ SAP GUI/Fiori, **application log**, trạng thái chứng từ và chuỗi chứng từ liên quan.
3. Phân biệt lỗi **dữ liệu chủ, dữ liệu giao dịch, số lượng, kỳ, phân quyền, cấu hình, tích hợp hoặc hệ thống kỹ thuật**.
4. Tính và đối chiếu một sai lệch thực tế trước khi quyết định có cần sửa dữ liệu hay không.
5. Chuẩn bị **evidence package** đủ để quyết định cách sửa, phê duyệt và kiểm thử lại mà không gây bút toán trùng hoặc sửa sai kỳ.

**Nguyên tắc xuyên suốt:** *Message là một dấu hiệu cần giải thích, không phải quyền tự động sửa dữ liệu.* Một thay đổi chỉ hợp lệ khi đã xác định **nguyên nhân gốc, phạm vi ảnh hưởng, phương án xử lý và người phê duyệt**.

## 2. Message SAP gồm những thông tin gì?

### 2.1. Đọc đủ cấu trúc thông báo

| Thành phần | Ý nghĩa | Câu hỏi phải trả lời |
|---|---|---|
| **Message text** | Câu hiển thị trên màn hình, có thể chứa biến động theo chứng từ | Câu được chép **nguyên văn** chưa, có thiếu phần bị cắt trên thanh trạng thái không? |
| **Message type / severity** | Phân loại thông báo trong cơ chế ứng dụng | Nó ngăn ghi dữ liệu, cảnh báo, thông tin hay báo thành công? Hành vi thực tế là gì? |
| **Message class/ID** | Nhóm message (namespace hoặc class) trong hệ thống | Đây là thông báo chuẩn SAP hay do khách hàng/đối tác tạo? |
| **Message number** | Mã số thông báo trong class | Có thể tra đúng long text/định nghĩa và phân biệt hai câu giống nhau không? |
| **Message variables/parameters** | Giá trị được thay vào câu: vật tư, plant, kỳ, đối tượng, lượng… | Đối tượng và giá trị **thực bị lỗi** là gì? |
| **Long text / explanation** | Diễn giải điều kiện, nguyên nhân có thể và hướng kiểm | Có phần *Diagnosis*, *Procedure* hay điều kiện áp dụng cần đọc không? |
| **Technical details** | Thông tin service, request, transaction, correlation ID, timestamp, field hoặc exception tùy ứng dụng | Có đủ để theo dõi ở backend và xác định phiên xử lý không? |
| **Related messages/logs** | Các dòng cùng batch, upload, update hoặc integration | Message trên cùng chỉ là tổng kết hay đã chỉ đến lỗi chi tiết ở dòng khác? |

Ví dụ **hoàn toàn minh họa**:

~~~text
Message type : E (Error)
Message class: ZMM_CTRL
Message no.  : 042
Short text   : Số lượng nhập 35 EA vượt số lượng còn lại 30 EA
Variables    : PO 4500001001 / Item 00010 / Plant P100
Long text    : Kiểm PO history và lượng đã nhận/đảo chứng từ trước khi thử lại
Timestamp    : 2026-12-15 10:35:00 (giả định)
~~~

**ZMM_CTRL / 042 là mã tự đặt cho tình huống đào tạo, không phải mã message SAP chuẩn đã được xác minh.** Việc ghi rõ ID và số rất quan trọng: người xử lý có thể gặp nhiều câu text gần giống nhau nhưng thực chất phát ra từ các bước kiểm tra khác nhau. Long text của message tự phát triển cũng chỉ đáng tin tới mức nhóm phát triển đã duy trì nó; phải đối chiếu với logic nghiệp vụ đang được sử dụng.

### 2.2. Severity không thể thay cho kiểm tra trạng thái chứng từ

Trong các ứng dụng ABAP/SAP GUI, message thường có type **S, I, W, E, A, X**. Tác động cụ thể còn phụ thuộc loại chương trình, ngữ cảnh xử lý và cách ứng dụng chuyển thông báo lên giao diện; Fiori/OData có thể trình bày hoặc gom severity theo cách khác.

| Type phổ biến | Ý nghĩa tham khảo | Điều cần xác minh |
|---|---|---|
| **S – Success** | Xử lý thành công ở bước thông báo | Chứng từ đã được tạo/posted thật chưa? Có bước bất đồng bộ hoặc task khác còn chờ không? |
| **I – Information** | Cung cấp thông tin | Có yêu cầu người dùng phản hồi/xem thêm điều kiện không? |
| **W – Warning** | Cảnh báo điều kiện bất thường hoặc rủi ro | Cho phép tiếp tục hay cần xác nhận? Nếu đã tiếp tục, chứng từ cuối có hợp lệ không? |
| **E – Error** | Ngăn hoặc bác bỏ bước xử lý trong ngữ cảnh hiện tại | Lỗi thuộc dòng nào, biến nào, có dòng khác đã ghi không? |
| **A – Abend/termination** | Dừng xử lý nghiêm trọng trong một số ngữ cảnh ABAP | Có update failure, log kỹ thuật, dữ liệu nào đã commit không? |
| **X – Exit/short dump** | Thường dẫn đến runtime error/dump | Đọc thông tin dump; không tự sửa dữ liệu chủ để chữa lỗi chương trình |

**Ví dụ:** thấy “Đã chuyển dữ liệu” trên frontend chưa đủ để tuyên bố **FI document đã được tạo** khi có luồng cập nhật bất đồng bộ hoặc giao tiếp hệ thống ngoài. Ngược lại, một cảnh báo W có thể đi kèm giao dịch đã posted; phải kiểm document number và trạng thái hiện tại, không thử ghi thêm một lần khi chưa biết lần đầu đã thành công hay chưa.

## 3. Trình tự đọc message cùng phần giải thích bổ sung

### Bước 1 — Ghi lại thông báo nguyên vẹn

Lưu message text đầy đủ, class/ID, number, type, biến động và thời gian. Nếu có nhiều dòng trong **message log**, không chỉ chụp dòng cuối có chữ “Processing failed”: cần thu cả dòng chỉ rõ nguyên nhân. Nếu nội dung bị cắt, mở **chi tiết/long text** trước khi kết luận.

### Bước 2 — Mở long text hoặc technical details

**SAP GUI:** tùy màn hình, có thể mở long text bằng cách chọn/nhấp đúp message trên thanh trạng thái hoặc dùng biểu tượng trợ giúp đi kèm. Nhiều chương trình có message list riêng với chức năng hiển thị long text. Thông tin message class/number có thể được tra trong **SE91** khi được phân quyền, nhưng SE91 là công cụ định nghĩa message, **không phải nơi tự sửa production message**.

**SAP Fiori/UI5:** mở message popover, dòng lỗi, phần *Show Details*, kỹ thuật hoặc liên kết được ứng dụng cung cấp. Ghi **app ID/name**, action đang thực hiện, request/correlation ID (nếu xuất hiện), backend service và item bị lỗi. Không giả định mọi ứng dụng Fiori đều hiển thị message class hoặc cùng một nút trợ giúp.

Đọc kỹ ba phần nếu có:

1. **Diagnosis/Reason:** kiểm tra điều kiện dẫn tới message.
2. **Procedure/What to do:** hướng xử lý được ứng dụng đề xuất; xác minh phạm vi và quyền trước khi làm.
3. **System/Technical information:** object, field, component, request, parameter hoặc message class để truy log.

Long text có thể nêu **nhiều nguyên nhân khả dĩ**. Hãy xem đây là danh sách giả thuyết cần kiểm, không phải kết luận nguyên nhân gốc tự động.

### Bước 3 — Kiểm item, trường, chứng từ gốc và trạng thái

Một message liên quan tới PO item **00010** không có nghĩa mọi dòng PO đều sai. Một lỗi “không tìm thấy tài khoản” ở billing item nhất định không có nghĩa business partner master sai. Xác định:

- **Source object:** PO, material document, sales order, delivery, billing, production order, FI document, master record, batch/warehouse task.
- **Header và item**: item number, material/service, plant, SLoc, cost object, tax code, account key, G/L.
- **Trạng thái trước khi xử lý:** draft, parked, saved, posted, approved, released, blocked, reversed, cleared, open/closed.
- **Thao tác đang thử:** create/change/post/reverse/clear/confirm/save, cùng user và thời điểm.
- **Bằng chứng đã ghi thành công:** document number, fiscal year/company code, log/update status, document flow.

Trước khi nhấn lại **Post**, phải chắc chắn không có chứng từ được tạo trong lần trước. Việc không nhìn thấy thông báo “Success” chưa chứng minh chưa có commit.

### Bước 4 — Đối chiếu dữ liệu hiện tại với dữ liệu tại thời điểm báo lỗi

Nếu dữ liệu đã được người khác sửa sau khi xảy ra lỗi, việc mở lại master hiện tại có thể cho ra thông số khác với lúc message phát sinh. Ghi **timestamp**, lịch sử thay đổi khi được hỗ trợ và mốc chứng từ. Tách vấn đề **tái hiện được** với vấn đề **đã hết do dữ liệu thay đổi**. Không tái hiện trên production bằng thao tác có thể ghi sổ nếu chưa được cấp quyền và phê duyệt.

### Bước 5 — Chỉ chọn hành động sau khi đối chiếu chứng cứ

Sửa số lượng trên chứng từ chỉ là một trong nhiều phương án. Có thể kết luận không được sửa gì ở chứng từ, mà phải:

- Hoàn tất một tác vụ kho chưa xác nhận;
- Kiểm kỳ FI/MM đang đóng hoặc ngày posting;
- Bổ sung xác định tài khoản theo cấu hình có phê duyệt;
- Sửa master bị thiếu/trùng theo quy trình;
- Khắc phục authorization hoặc lỗi interface;
- Hoặc xác nhận message là **cảnh báo nghiệp vụ hợp lệ** và từ chối xử lý giao dịch.

## 4. “Thông tin bổ sung” phải gồm cả ngữ cảnh nghiệp vụ

### 4.1. Phiếu dữ liệu ngữ cảnh

| Nhóm | Trường cần thu | Vì sao cần? |
|---|---|---|
| Hệ thống | Environment (DEV/QAS/PRD), client, ứng dụng, transaction/app ID, release | Khác hệ thống/cấu hình có thể cho message khác |
| Người và thời gian | User/role (không lưu mật khẩu), timestamp có múi giờ, session hoặc job ID | Gắn với quyền và phiên chạy |
| Tổ chức | Company code, plant, SLoc, purchasing organization, sales area, warehouse | Không áp sai rule từ đơn vị khác |
| Đối tượng giao dịch | Document number, item, material, business partner, order, delivery, batch | Xác định dòng cần kiểm, tránh kết luận toàn chứng từ |
| Trạng thái | Open/posted/reversed/cleared/released/blocked, approval, queue status | Phân biệt lỗi với giao dịch chưa hoàn thành |
| Số liệu | Quantity, base UoM, price, document/local currency, exchange rate, tax | Truy phép tính và sai lệch định lượng |
| Ngày/kỳ | Document date, posting date, entry date, fiscal period, rate date | Tách lỗi kỳ, ngoại tệ và cut-off |
| Đối tượng FI/CO | G/L account, tax code, cost center, profit center, production order, WBS | Xác định liên phân hệ và đối tượng bị tác động |
| Log | Message class/number, long text, application log, correlation ID, stack/dump khi có | Phân biệt triệu chứng và nguyên nhân |

**Không phải mọi message đều cần toàn bộ trường.** Chọn các trường giải thích được điều kiện cụ thể; nếu thiếu một trường bắt buộc để phân biệt hai giả thuyết, ghi rõ “chưa đủ bằng chứng” thay vì đoán.

### 4.2. Những lỗi “trông giống nhau” nhưng khác nguyên nhân

| Short message nhìn thấy | Nguyên nhân có thể khác nhau | Thông tin bổ sung cần lấy |
|---|---|---|
| “Không tìm thấy dữ liệu” | Filter sai, plant không phù hợp, master chưa mở rộng, quyền không đủ, bản ghi chưa đồng bộ | Object ID, organizational key, authorization, request/correlation ID |
| “Số lượng không hợp lệ” | Unit conversion, lượng mở, reversal/return, stock type, tolerance | PO history, movement history, base UoM, quantity fields |
| “Không thể ghi sổ” | Kỳ đóng, tài khoản chưa xác định, trạng thái chứng từ, lỗi kỹ thuật | Long text, posting date, account assignment, FI/log details |
| “Giá trị không cân” | Currency/rounding, tax, price difference, entry nhiều dòng, FI interface | Currency type, item amounts, tax lines, balancing entries |
| “Vật tư không sẵn có” | Không có unrestricted stock, batch, storage location, reservation, warehouse process | Stock overview, batch, special stock, requirement date, documents |
| “Chưa xử lý thành công” | Một item lỗi, queue đang chờ, update fail hoặc acknowledgement trễ | Item-level log, job ID, processing status, downstream document |

Một message tiếng Việt đã được dịch hoặc rút gọn trên màn hình có thể che điều kiện cụ thể. Nếu cần, người xử lý phải giữ **original text/message ID** và có thể so bản ngôn ngữ hệ thống để tránh hiểu sai thuật ngữ.

## 5. Công cụ tra cứu bổ sung theo từng tình huống

| Công cụ/điểm xem tham khảo | Phù hợp khi | Điều cần kiểm, không nên làm |
|---|---|---|
| **Long text của message / SE91** | Có class/number, cần hiểu điều kiện message | Tra định nghĩa, không đổi message hoặc sửa code tùy tiện |
| **SLG1 – Application Log** | Ứng dụng có ghi business application log, batch/interface xử lý nhiều dòng | Object/subobject, external ID, thời gian, log handle và các thông báo chi tiết |
| **SM37 – Background Jobs** | Lỗi khi chạy job hoặc chương trình định kỳ | Job log, step, spool, status và thời gian |
| **ST22 – ABAP Runtime Errors** | Dump/exception loại X hoặc lỗi chương trình | Component, exception, program/stack và thời gian; cần chuyển ABAP/Basis nếu là lỗi kỹ thuật |
| **SM13 – Update Requests** | Có dấu hiệu update task thất bại sau save/post | Update status và nguyên nhân; không tự xử lý/repeat khi chưa xác định commit |
| **SM12 – Lock Entries** | Message đối tượng đang bị khóa bởi session/user khác | Lock owner, object, thời gian; không xóa khóa của người khác khi chưa điều tra |
| **SMQ1/SMQ2 – qRFC Queues** | Giao tiếp bất đồng bộ hoặc tích hợp ứng dụng dùng qRFC | Queue state, LUW, transaction ID; không tự xử lý lại nhiều lần |
| **SU53** và cơ chế log phân quyền thích hợp | Có bằng chứng authorization check failed | Đối tượng phân quyền và ngữ cảnh user; không cấp quyền rộng theo suy đoán |
| **MIGO/MB51, ME23N, MMBE** | Nhập xuất/chuyển hàng, PO và số lượng tồn | Item, movement, reversal, PO history, stock category |
| **MIR4/MIRO, FB03** | Invoice verification, FI posting | Tax, price variance, invoice/accounting document, blocking reason |
| **VA03/VL03N/VF03** | Sales order, delivery, billing | Document flow, PGI, pricing, FI accounting status |
| **CO03, order confirmations** | Lệnh sản xuất và tiêu hao | Production order status, component/reservation, confirmation, FI/CO |

Đây là các **điểm kiểm tùy hệ thống**, không phải một danh sách yêu cầu mọi người dùng phải có quyền kỹ thuật. Nhiều ứng dụng SAP S/4HANA cung cấp Fiori app, Monitor hoặc log thay thế giao dịch SAP GUI; chỉ dùng công cụ được tổ chức cấp phép. Khi có hệ thống ngoài SAP, kiểm cả **outbound/inbound monitoring, mapping và acknowledgement** theo kiến trúc tích hợp cụ thể.

### 5.1. Bằng chứng log không đồng nhất với bằng chứng nghiệp vụ

Một log ghi “sent successfully” có thể chỉ xác nhận message được gửi đi, **không xác nhận** hệ thống đích đã post FI hoặc nhập kho. Ngược lại, hệ thống đích có thể đã commit nhưng phản hồi bị chậm; bấm gửi lại có thể tạo trùng. Phải gắn **correlation ID / business key → chứng từ đích → trạng thái posting thực**.

Trong chương trình nhiều dòng, message log có thể gồm:

~~~text
Upload completed with errors
  Item 00010: Passed validation
  Item 00020: Account assignment missing
  Item 00030: Processing skipped because item 00020 failed
Summary: 1 success, 1 failure, 1 skipped
~~~

**Ví dụ trên chỉ minh họa cấu trúc log**, không nói SAP luôn commit một phần dữ liệu. Nếu bỏ qua dòng 00020 mà “sửa” item 00030, người dùng đang xử lý **hậu quả**, không phải nguyên nhân.

## 6. Phân loại giả thuyết trước khi thay đổi

| Nhóm nguyên nhân | Dấu hiệu bổ sung | Việc cần làm trước khi sửa |
|---|---|---|
| **Master data** | Material/BP chưa mở rộng tới plant/sales area, account classification thiếu, batch không tồn tại | Kiểm master đúng organization, hiệu lực và trạng thái phê duyệt |
| **Transactional data** | PO item, số lượng, UoM, quantity/price/tax trên chứng từ sai | So nguồn chứng từ, lịch sử và trạng thái document item |
| **Business rule/tolerance** | Overdelivery, invoice variance, credit limit, quality block | Đọc rule/tolerance và chính sách; lỗi có thể là hệ thống đang bảo vệ quy trình |
| **Configuration** | Account determination, movement/stock type, pricing, tax procedure, posting period | Kiểm customizing **đúng company/plant/process** và tác động sửa đổi |
| **Authorization/lock** | Access denied, record locked, role thiếu | Kiểm user role, SU53/log hoặc owner của lock; không sửa dữ liệu để vượt quyền |
| **Timing/cut-off** | Posting date ngoài kỳ, batch chưa hoàn tất, queue chậm | Kiểm mốc ngày/kỳ, trạng thái workflow và tích hợp |
| **Technical/program defect** | Short dump, null/format parsing, update task failed | Chuyển technical team kèm log, bước tái hiện có kiểm soát |
| **Data inconsistency thật** | Hai chứng từ nguồn-đích mâu thuẫn sau cùng cut-off và cùng khóa | Có biên bản xác minh, phê duyệt correction/reversal và hậu kiểm |

**Không sửa master data chỉ vì một message chứa tên master.** Ví dụ material có tồn ở SLoc khác nhưng nghiệp vụ yêu cầu đúng SLoc hiện tại: sửa SLoc trên chứng từ, thực hiện chuyển kho hợp lệ hoặc đổi kế hoạch cấp hàng có thể là lựa chọn đúng; việc tạo tồn ảo cho SLoc đang thiếu là sai.

## 7. Ví dụ chi tiết P2P: cảnh báo nhận quá số lượng còn lại

### 7.1. Dữ kiện ban đầu

Giả sử một doanh nghiệp có PO **4500001001**, item **00010**, plant **P100**, storage location **RM01**, vật tư **MAT-A**, đơn vị cơ sở **EA**, không quản lý batch trong ví dụ. Đơn hàng được đặt **100 EA**. Ở thời điểm người dùng chuẩn bị tạo goods receipt mới:

| Chứng từ/hoạt động | Quantity có hiệu lực trong ví dụ | Giải thích |
|---|---:|---|
| PO item 00010 | **100 EA** | Lượng đặt hàng ban đầu |
| GR 1, movement 101 | **+80 EA** | Đã nhận theo PO |
| Reversal của một phần GR, movement 102 trong ví dụ | **−10 EA** | Đã đảo một phần lượng nhận; phải xác minh chứng từ thực |
| **Net received** | **70 EA** | 80 − 10 |
| **Open quantity, theo giả định đơn giản** | **30 EA** | 100 − 70 |
| Lượng đang nhập ở GR mới | **35 EA** | Yêu cầu của người dùng |

Trong ví dụ, không có delivery completed indicator, overdelivery tolerance, return ngoài dòng đảo được nêu, chuyển đơn vị, schedule line phức tạp hoặc nghiệp vụ đặc biệt. Trên hệ thống thật, **open quantity** và khả năng cho phép overdelivery còn phụ thuộc PO history, tolerance, trạng thái item, returns và cấu hình.

Phép tính:

\[
\begin{aligned}
Q_{\mathrm{net\ received}} &= 80-10=70\ \mathrm{EA},\\
Q_{\mathrm{open}} &= 100-70=30\ \mathrm{EA},\\
Q_{\mathrm{attempt}}-Q_{\mathrm{open}} &= 35-30=5\ \mathrm{EA}.
\end{aligned}
\]

Một message ví dụ:

~~~text
Type: E (hoặc W tùy ngữ cảnh/rule; đây là tình huống minh họa)
Text: Lượng GR mới 35 EA vượt lượng còn lại 30 EA cho PO item 00010
Context: PO 4500001001; plant P100; material MAT-A
More information: Check PO history, reversal postings,
                  overdelivery tolerance and item completion status
~~~

**Không gán message này một mã SAP chuẩn chưa xác minh.** Cùng trường hợp có thể được cho phép, cảnh báo hoặc ngăn ghi theo **overdelivery tolerance**, cấu hình nghiệp vụ và loại PO. Muốn nói message “đúng” hay “sai” phải đọc long text và kiểm chính sách công ty.

### 7.2. Trình tự điều tra

1. Trong **ME23N/PO history**, xác minh PO item **100 EA**, GR **80 EA** và reversal **10 EA** còn hiệu lực. Kiểm số chứng từ, ngày posting, movement và item tham chiếu.
2. Trong **MIGO**, xem proposed quantity, UoM, plant, SLoc, tham chiếu PO/item; **chưa nhấn Post lại**.
3. Đọc **long text/message details** để biết điều kiện vượt tolerance đang áp dụng. Kiểm trạng thái delivery completed, overdelivery setting và rule phê duyệt.
4. Tính lại **open quantity 30 EA** và chênh **5 EA**; so với chứng từ giao hàng hoặc packing list thực tế.
5. Chốt tình huống: nhà cung cấp giao 30 hay 35 EA? Nếu thực tế nhận 35, chính sách cho overdelivery thế nào? Có cần quyết định bổ sung PO/điều chỉnh chứng từ được phê duyệt không?
6. Chỉ sau phê duyệt mới tiếp tục thao tác hợp lệ. Nếu yêu cầu thực sự là nhận **30 EA**, việc sửa số dòng GR đề xuất từ 35 về 30 có thể đúng; nếu thực nhận **35 EA**, không được “giảm trên SAP còn 30” chỉ để vượt kiểm tra.

### 7.3. Điều gì xảy ra nếu sửa nhầm?

- Tăng PO từ 100 lên 105 khi chưa có thỏa thuận có thể làm sai cam kết mua hàng và kiểm soát ngân sách.
- Tự xóa thông tin reversal 10 EA sẽ làm **net receipt = 80 EA**, lượng mở = 20 EA, khiến đối chiếu càng sai.
- Post tiếp 35 EA khi không được phép sẽ tạo **overreceipt 5 EA**; sau đó có thể ảnh hưởng tồn kho, GR/IR, invoice matching và FI.
- Chuyển SLoc sang địa điểm khác chỉ để bỏ message số lượng **không giải quyết bản chất PO remaining quantity**, vì lỗi nằm ở tham chiếu PO/item.

### 7.4. Kết quả nghiệm thu tình huống được phép nhận 30 EA

Nếu đã xác minh thực nhận **30 EA**, giao dịch mới được post thành công và không có ngoại lệ khác, kết quả sau posting:

~~~text
PO quantity         100 EA
Prior net received   70 EA
New confirmed GR     30 EA
Net received total  100 EA
Open quantity         0 EA
~~~

Chỉ được công nhận **PASS** khi có material document thật, PO history cập nhật đúng, số lượng/stock type tại RM01 phù hợp và chứng từ FI/GR-IR (nếu có) được đối chiếu. Một thông báo “Saved” chưa phải bằng chứng kiểm soát toàn chuỗi.

## 8. Tình huống FI: lỗi kỳ ghi sổ không phải lỗi dữ liệu master

### 8.1. Dữ kiện và message

Một FI journal entry hoặc invoice verification liên quan company code **C100**, document date **31/12/2026**, nhưng người dùng nhập **posting date 03/01/2027**. Môi trường thử nghiệm được giả định dùng fiscal year trùng năm dương lịch. Một thông báo nói đại ý:

~~~text
Cannot post to period 01/2027 for company code C100.
See posting period configuration and authorization.
~~~

**Đây là câu ví dụ minh họa, không khẳng định một message ID SAP thực tế.** Chỉ từ câu này, không thể kết luận cần mở kỳ, chuyển ngày ghi sổ hay sửa company code.

### 8.2. Đọc message và đối chiếu

| Kiểm tra | Câu hỏi |
|---|---|
| **Long text** | Message nói kỳ đóng ở FI, MM, ledger hay do loại tài khoản cụ thể? |
| **Company code/fiscal year variant** | C100 tính tháng 01/2027 thành fiscal period nào? Có kỳ đặc biệt không? |
| **Document date vs posting date** | Ngày chứng từ gốc 31/12 khác ngày ghi sổ 03/01. Kỳ phải theo **posting date**, không mặc định theo document date. |
| **Posting period control** | Kỳ được mở cho company, account type hoặc posting rule nào? |
| **MM period nếu có hàng hóa** | Goods movement có thêm kiểm soát kỳ tồn kho và movement posting không? |
| **Authorization** | User có quyền ở kỳ/loại tài khoản đang thao tác không? |
| **Chứng từ đã có** | Có FI document hoặc parked document được tạo trong lần thử trước không? |
| **Chính sách cut-off** | Finance muốn ghi kỳ nào, đã được phê duyệt và đủ căn cứ chưa? |

Nếu được cấp quyền xem, có thể tham khảo cấu hình kiểm soát kỳ FI (ví dụ các điểm cấu hình như **OB52** trên hệ thống phù hợp) và nhật ký ứng dụng. **Không tự mở kỳ kế toán** hoặc đổi posting date sang **31/12/2026** để vượt message: làm vậy có thể ghi sai kỳ tài chính, sai số dư đã khóa và ảnh hưởng báo cáo thuế. Cần chuyển Finance/Basis hoặc quản trị hệ thống theo ownership thực tế.

### 8.3. Phân biệt ngày và tỷ giá

Trong một invoice ngoại tệ, document date, posting date và exchange-rate/translation date có thể khác nhau. Nếu đổi posting date, kỳ FI có thể đổi và quy tắc quy đổi tiền có thể chịu ảnh hưởng tùy ứng dụng. Vì vậy **sửa ngày vì message kỳ** chưa chắc trung tính về giá trị VND/EUR, số thuế và công nợ. Trước thao tác phải biết hệ thống dùng **currency type, rate type và translation date** nào.

## 9. Tình huống SD và sản xuất: truy log từ chứng từ nguồn

### 9.1. SD billing không tạo được accounting document

Một billing document đã được lập, nhưng trong document flow chưa có FI accounting document như mong đợi. Message tóm tắt có thể nói **“Không xác định được tài khoản”**.

Trước khi sửa customer master hoặc tax code:

1. Kiểm **billing document và accounting status** trong ứng dụng SD/VF03 hoặc Fiori tương ứng, item, sales organization, company code, billing date.
2. Đọc **message chi tiết**: thiếu account key, G/L, tax account hay có lỗi khác khi chuyển sang FI? Có nhiều item và chỉ một item lỗi không?
3. Kiểm **pricing/tax conditions**, account assignment group của customer/material và **account determination** được cấu hình cho đúng sales area/company code và nghiệp vụ.
4. Kiểm **posting period, currency, exchange-rate/tax date, revenue recognition rule nếu có** và trạng thái chứng từ.
5. Phân biệt **dữ liệu thiếu do master** với **rule/config chưa có**; nếu rule thiếu thì giải pháp là yêu cầu customizing được duyệt, không tạo G/L tùy tiện hoặc đổi customer để qua lỗi.
6. Khi sửa xong, thực hiện bước release/reprocess đúng quy trình và **kiểm tránh tạo FI document trùng**, đối chiếu G/L doanh thu, thuế, công nợ và profit center.

**Lưu ý:** SD billing tồn tại không đồng nghĩa FI đã post. Không dùng doanh thu trong báo cáo billing thay thế ngay cho số FI trước khi kiểm trạng thái accounting transfer.

### 9.2. PP goods issue báo vật tư không đủ

Production order cần xuất **40 EA** nguyên vật liệu tại plant **P100**, SLoc **RM01**. MM stock overview cho thấy:

| Vùng/loại tồn minh họa | Số lượng |
|---|---:|
| RM01 – unrestricted-use | **32 EA** |
| RM01 – quality inspection | **15 EA** |
| SLoc khác trong plant – unrestricted-use | **20 EA** |
| Tổng plant mọi loại tồn | **67 EA** |

Nếu nghiệp vụ yêu cầu xuất **40 EA unrestricted tại RM01**, số khả dụng theo góc nhìn tồn tức thời đơn giản ở RM01 chỉ **32 EA**, thiếu **8 EA**. Không cộng 15 EA quality hoặc 20 EA ở SLoc khác vào lượng này khi chưa có chuyển trạng thái/chuyển SLoc được thực hiện đúng.

Message “không đủ tồn” có thể còn chịu ảnh hưởng **batch, special stock, reservation, negative stock setting, thời điểm movement và các quy tắc khác**; số 32 không tự chứng minh mọi hệ thống sẽ chặn đúng 8 EA. Đọc message chi tiết để xác định *plant, SLoc, batch, stock category, quantity, movement type và posting date* mà hệ thống thực sự kiểm.

Các hướng xử lý cần phê duyệt có thể gồm: bổ sung hàng bằng chứng từ nhận, chuyển SLoc hợp lệ, hoàn tất kiểm tra chất lượng để release lượng được phép, hoặc điều chỉnh kế hoạch sản xuất. **Không tạo goods receipt giả hoặc đổi sang SLoc khác chỉ để tắt message.** Sau xử lý, đối chiếu production order/reservation, material document (thường movement 261 khi áp dụng) và chi phí thực tế CO nếu có.

## 10. Cây quyết định trước khi sửa dữ liệu

~~~mermaid
flowchart TD
    A["Nhận message từ SAP"] --> B["Lưu nguyên văn: type, class, number, biến, timestamp"]
    B --> C["Đọc long text/technical details và các log liên quan"]
    C --> D["Xác định document, item, company/plant, trạng thái và bước xử lý"]
    D --> E{"Chứng từ đã post/commit chưa?"}
    E -- "Chưa rõ" --> F["Tra document flow, application/update log, correlation ID"]
    F --> E
    E -- "Đã có" --> G["Không post lại; so chứng từ hiện có và trạng thái sau ghi"]
    E -- "Chưa có" --> H["Đối chiếu quantity, UoM, ngày/kỳ, account, quyền và cấu hình"]
    H --> I{"Đã xác nhận nguyên nhân gốc?"}
    I -- "Chưa" --> J["Ghi thiếu bằng chứng, chuyển đúng owner"]
    I -- "Rồi" --> K{"Thuộc loại nào?"}
    K -- "Dữ liệu nguồn" --> L["Đề xuất correction theo nghiệp vụ và phê duyệt"]
    K -- "Cấu hình/quyền/kỳ" --> M["Chuyển chủ sở hữu cấu hình, Security hoặc Finance"]
    K -- "Technical/tích hợp" --> N["Chuyển ABAP/Basis/Integration với log/correlation ID"]
    L --> O["Kiểm thử lại, đối chiếu chứng từ và lưu evidence"]
    M --> O
    N --> O
    G --> O
~~~

Sơ đồ nhấn mạnh hai nút chặn:

1. **Không chắc giao dịch đã ghi thành công hay chưa → không tự thử post lại.**
2. **Chưa xác nhận nguyên nhân gốc → không sửa dữ liệu chỉ dựa trên short text.**

Ở môi trường production, ngay cả “sửa dữ liệu nguồn” có vẻ đơn giản cũng có thể ảnh hưởng bút toán FI/CO, tồn kho, tài khoản thuế, kỳ hoặc tích hợp; áp dụng quy trình kiểm soát thay đổi và phân quyền của doanh nghiệp.

## 11. Mẫu ticket phân tích message

### 11.1. Mẫu có thể dùng cho Functional và Technical

~~~text
Incident ID:
Environment / Client / Release:
Process: P2P | O2C | Production | FI/CO | Logistics | Integration
Application / Transaction:
Business impact: đơn vị, giao dịch bị chặn, mức độ khẩn cấp
User role / Operation / Timestamp (kèm timezone):

Message:
  Type:
  Class/ID:
  Number:
  Full short text:
  Variables:
  Long text / Diagnosis / Procedure:
  Technical details / Correlation ID:

Business context:
  Company code / Plant / SLoc / Warehouse:
  Purchasing org / Sales area / Controlling area:
  Source document / item:
  Expected target document / item:
  Material / Partner / Cost object:
  Quantity / Base UoM / Amount / Currency:
  Document date / Posting date / Fiscal period / Rate date:
  State before attempt:
  State after attempt:

Evidence:
  Application log / job log reference:
  Source document history:
  Existing follow-on documents and reversals:
  Relevant configuration/master snapshot:
  Exact steps to reproduce safely in nonproduction:

Analysis:
  Confirmed facts:
  Competing hypotheses:
  Ruled-out causes:
  Confirmed root cause or remaining uncertainty:
  Proposed fix and side effects:
  Risk to MM / SD / FI / CO / Tax:
  Owner / Approver:
  Test case and expected result:
  Retest evidence / Closing decision:
~~~

Chỉ ghi **thông tin cần cho chẩn đoán**: xóa/che số tài khoản ngân hàng cá nhân, thông tin định danh nhạy cảm, mật khẩu, session token, payload chứa bí mật trước khi chuyển ticket ra khỏi nhóm có quyền. **Không đưa thông tin mật vào ảnh chụp hoặc log gửi bên ngoài** chỉ để mô tả một message.

### 11.2. Ví dụ ticket rút gọn P2P

| Trường | Nội dung minh họa |
|---|---|
| Incident | INC-P2P-002 |
| Message | ZMM_CTRL/042 giả định, type E: GR 35 EA > open 30 EA |
| Ngữ cảnh | PO 4500001001/00010, P100/RM01, MAT-A |
| Bằng chứng nguồn | PO 100; GR 101 +80; reversal 102 −10 |
| Phép tính | Net receipt 70; open 30; attempted 35; excess 5 EA |
| Điều đã loại trừ trong ví dụ | Không có UoM conversion, batch hoặc return khác |
| Việc còn cần xác minh | Lượng thực nhận và overdelivery tolerance/approval |
| Quyết định | Không post khi chưa xác nhận lượng 30 hay 35 |
| Hậu kiểm khi nhận 30 | PO history net100, material doc hợp lệ, số lượng tồn/GR-IR đối chiếu |

## 12. Phép kiểm bắt buộc trước và sau khi sửa

### 12.1. Kiểm trước khi thay đổi

| Câu hỏi | Nếu câu trả lời là “chưa biết” |
|---|---|
| Message class/number và long text đã lưu chưa? | Chưa xác định chính xác điều kiện gây message |
| Có bằng chứng chứng từ chưa post không? | Nguy cơ tạo trùng nếu retry |
| Đã đối chiếu business object/item đúng tổ chức chưa? | Nguy cơ sửa sai material/plant/company |
| Số lượng, currency, UoM và ngày đã quy về cùng chuẩn chưa? | Nguy cơ coi chênh lệch đơn vị là lỗi dữ liệu |
| Có reversal, return, clearing, pending task hoặc queue không? | Nguy cơ bỏ qua bút toán/tác vụ đã phát sinh |
| Quy tắc được duyệt có thực sự cho phép giao dịch không? | Nguy cơ sửa để vượt kiểm soát nghiệp vụ |
| Có đủ phân quyền, phê duyệt và kế hoạch rollback/reversal không? | Không đủ điều kiện can thiệp production |

### 12.2. Kiểm sau khi xử lý

1. Message ban đầu đã hết **do đúng nguyên nhân** hay chỉ được che/đổi severity?
2. Chứng từ nguồn và chứng từ đích có đầy đủ **ID + item + company code/fiscal year**, không trùng?
3. Số lượng, UoM, stock type, giá, document/local currency và kỳ ghi sổ có khớp nguồn?
4. Nếu có FI/CO: accounting document, G/L, tax code, cost center/order và bút toán đối ứng đúng?
5. Nếu có interface/warehouse: queue/task hoàn tất, không còn pending LUW hoặc business status lệch?
6. Đã retest **các tình huống lân cận** để bảo đảm thay đổi không gây lỗi mới?
7. Ticket có log sau sửa, người phê duyệt và bằng chứng đóng ngoại lệ?

**Đọc lại kết quả ở hệ thống đích** quan trọng hơn việc message không còn hiển thị. Một lỗi được “giải” bằng đổi thông báo từ E thành W nhưng vẫn cho phép hạch toán sai là thất bại về kiểm soát nghiệp vụ.

## 13. Ma trận test cho kỹ năng đọc message

| Test ID | Tình huống | Kết quả mong đợi |
|---|---|---|
| MSG-01 | Short text bị cắt trên status bar | Tester mở long text, lưu full message và ID |
| MSG-02 | Hai message cùng text nhưng khác class/number | Không gộp thành một nguyên nhân khi chưa kiểm |
| MSG-03 | Một upload có message tổng và lỗi ở dòng 00020 | Xác định đúng item gây lỗi từ log |
| MSG-04 | Message W nhưng người dùng đã post | Kiểm chứng từ thật, không retry trùng |
| MSG-05 | Message S nhưng downstream interface đang chờ | Phân biệt bước đã success với FI/đích chưa success |
| MSG-06 | PO GR có reversal | Tính net received/open qty, không chỉ cộng các GR dương |
| MSG-07 | GI thiếu unrestricted tại SLoc | Không cộng stock quality và SLoc khác |
| MSG-08 | Posting date nằm kỳ chưa mở | Chuyển đúng Finance/owner; không tự đổi ngày |
| MSG-09 | Billing không tạo FI account | Đọc accounting status và account determination |
| MSG-10 | Master cùng mã nhưng khác plant/company | Kiểm đúng organizational key và validity |
| MSG-11 | Lỗi authorization | Xem log theo role; không sửa dữ liệu để vượt quyền |
| MSG-12 | Queue có transaction đã được xử lý ở đích | Không reprocess gây trùng; xác minh business key |
| MSG-13 | Message custom thiếu long text | Ghi log, quy tắc và giả thuyết; chuyển đúng dev owner |
| MSG-14 | Hậu kiểm sau correction | Chứng minh chứng từ/số liệu/kỳ/đối tượng đúng, có approval |

## 14. Bài tập thực hành

Một công ty có plant **P200**, SLoc **RM02**, PO **4500002002** item **00010** đặt **240 EA** vật tư **MAT-B**. Đơn vị cơ sở của vật tư và đơn vị trên tất cả chứng từ trong bài đều là **EA**, không có batch/special stock, delivery completed indicator hay overdelivery tolerance được phê duyệt. Tình huống học tập giả định:

- GR 1: **+180 EA** (ghi bằng movement 101 theo quy trình ví dụ).
- Reversal một phần GR 1: **−20 EA** (movement 102 trong ví dụ).
- Nhân viên chuẩn bị GR 2 với **85 EA**; màn hình xuất hiện thông báo chưa rõ mã: **“Quantity exceeds open quantity”**.
- Sau đó ở một **nghiệp vụ độc lập** tại company code **C200**, một hóa đơn có document date **30/11/2026** và posting date **02/12/2026** bị báo **“Posting not allowed for period 12/2026”**. Giả sử năm tài chính trùng dương lịch; không có dữ liệu nào cho biết Finance đã mở kỳ 12/2026.

**Yêu cầu:**

1. Tính **net GR**, **open quantity** và **mức vượt** của GR 2.
2. Nêu những thông tin/message details và chứng từ phải kiểm trước khi quyết định sửa GR 2.
3. Nếu lượng thực nhận GR 2 đã được đối tác và người nhận xác nhận chỉ **80 EA**, sau khi post đúng thì lượng nhận ròng theo PO là bao nhiêu?
4. Nếu thực nhận là **85 EA**, có được tăng PO lên 245 hoặc tách GR sang SLoc khác để vượt message không? Cần quyết định/bằng chứng gì?
5. Trong nghiệp vụ invoice C200, vì sao **document date 30/11** không cho phép tự đổi **posting date 02/12** về 30/11? Cần kiểm những nhóm nguyên nhân nào?
6. Chỉ ra ít nhất **năm trường bằng chứng** phải lưu trong ticket và một cách hậu kiểm cho mỗi tình huống.

<details>
<summary>Đáp án tự đối chiếu</summary>

**1.** Net GR trước lần 2 = \(180-20=160\) EA. Open quantity = \(240-160=80\) EA. GR 2 đề xuất 85 EA vượt **5 EA**.

**2.** Lưu **full message, type, class/number nếu hiển thị, long text, time/app**, PO/item 4500002002/00010, plant P200/SLoc RM02, material MAT-B, PO history, chứng từ GR 101 và reversal 102, UoM, completion status, delivery/tolerance settings; kiểm lượng thực nhận. Không nhấn Post lại khi chưa biết trạng thái lần thử.

**3.** Nếu thực nhận là 80 EA, GR mới 80 EA và các điều kiện được phép, net GR = \(160+80=240\) EA; open = **0 EA**. Hậu kiểm PO history, material document và IM stock.

**4.** Không tự tăng PO hoặc đổi SLoc để “né” message. Phải xác nhận hàng thực nhận 85, thỏa thuận với supplier, overdelivery tolerance, quy trình thay đổi PO/nhận vượt theo phê duyệt và tác động GR/IR, invoice, FI. Điều chỉnh nào cũng phải có chứng từ/hành vi nghiệp vụ phù hợp.

**5.** Document date thể hiện ngày trên hóa đơn, còn posting date và fiscal variant quyết định kỳ FI. Ngày 02/12 có thể bị chặn do kỳ đóng, quyền hoặc rule khác. Kiểm **long text, company code C200, fiscal year variant, FI posting-period control, authorization, loại tài khoản và trạng thái hóa đơn**, và thêm **MM period** nếu invoice liên quan hàng hóa. Thay ngày sang 30/11 để đi vòng kỳ có thể sai cut-off, thuế và tỷ giá; cần quyết định của Finance.

**6.** Ticket cần, ví dụ: **message ID/text/long text**, user và timestamp, environment/app, company/plant/SLoc, document/item, quantity/UoM, posting date/fiscal period, PO history/FI document status, proposed correction và approval. Hậu kiểm P2P: **net GR = 240**, open = 0, material document hợp lệ; hậu kiểm FI: **FI document ở kỳ được duyệt** và các dòng G/L/tax/currency đúng, không ghi trùng.

</details>

## 15. Kết luận và nguồn tra cứu

Kỹ năng chẩn đoán SAP Functional không bắt đầu bằng thao tác sửa field, mà bằng **đọc message đầy đủ → mở thông tin bổ sung → đối chiếu chứng từ, tổ chức và trạng thái → xác nhận nguyên nhân → phê duyệt xử lý → kiểm chứng sau sửa**. Một message có thể báo sai dữ liệu, nhưng cũng có thể cho thấy hệ thống đang **chặn đúng một nghiệp vụ không được phép**. Để giữ sự toàn vẹn MM, SD, PP, FI và CO, luôn giải thích được **vì sao cần thay đổi** trước khi giải thích **thay đổi thế nào**.

Nguồn tìm hiểu theo đúng phiên bản triển khai tại **SAP Help Portal** (https://help.sap.com): *Messages and Long Texts in SAP*, *Application Log*, *Message Handling in SAP Fiori Apps*, *Inventory Management – Goods Movements and PO History*, *Invoice Verification*, *Posting Periods in Financial Accounting*, *Sales Billing and Accounting Interface*, *Production Order Goods Movements* và *Integration Monitoring*. Nếu message thuộc chương trình khách hàng, đối chiếu thêm tài liệu thiết kế, định nghĩa class và quy trình phê duyệt của doanh nghiệp thay vì giả định hành vi giống SAP standard.
