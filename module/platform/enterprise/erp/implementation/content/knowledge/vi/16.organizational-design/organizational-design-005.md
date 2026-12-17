# Lịch tài chính, kỳ hạch toán và quy tắc khóa hoặc mở kỳ

## 1. Vì sao lịch tài chính và kỳ hạch toán phải được thiết kế từ đầu?

ERP ghi nhận giao dịch theo thời điểm nghiệp vụ, ngày hạch toán, pháp nhân, sổ kế toán và kỳ tài chính. Nếu lịch tài chính hoặc quy tắc khóa kỳ không được thống nhất trước khi cấu hình, cùng một giao dịch có thể bị ghi vào sai kỳ; hóa đơn đã nhận nhưng chưa ghi sổ bị bỏ sót; kho tiếp tục xuất sau khi số liệu đã đối soát; hoặc một đơn vị mở lại kỳ mà không thông báo cho nhóm hợp nhất. Những vấn đề này ảnh hưởng trực tiếp tới báo cáo, đối soát, kiểm toán và khả năng vận hành nhiều đơn vị.

**Lịch tài chính (fiscal calendar)** xác định năm tài chính, kỳ và các mốc thời gian dùng cho ghi nhận, báo cáo và khóa sổ. **Kỳ hạch toán (accounting/posting period)** là khoảng thời gian mà một loại giao dịch được phép ghi nhận vào sổ kế toán. **Khóa kỳ (period close)** là việc giới hạn hoặc ngăn ghi nhận thêm giao dịch vào kỳ đã hoàn tất các bước kiểm soát. **Mở lại kỳ (reopen period)** là ngoại lệ có phê duyệt để cho phép ghi nhận hoặc điều chỉnh trong một kỳ đã khóa.

Trong phạm vi **ERP_IMPLEMENTATION** — lập kế hoạch và triển khai ERP từ lựa chọn giải pháp, khảo sát chênh lệch đến nghiệm thu và hỗ trợ vận hành; tổ chức tích hợp, phân quyền, di chuyển và đối soát dữ liệu, kiểm thử liên phòng ban và chuyển đổi hệ thống — thiết kế lịch tài chính cần nối nghiệp vụ mua hàng, bán hàng, kho, tài sản, tiền lương, thuế, ngân hàng, kế toán tổng hợp và báo cáo hợp nhất. Quy tắc khóa/mở kỳ phải đi cùng phân quyền, workflow, tích hợp, cut-off, migration, kiểm thử và runbook vận hành.

### Kết quả học tập

Sau bài này, người học có thể:

1. Phân biệt năm tài chính, kỳ tài chính, kỳ hạch toán, ngày chứng từ và ngày hạch toán.
2. Xác định lịch theo pháp nhân, sổ kế toán, đồng tiền và nhu cầu báo cáo tập đoàn.
3. Thiết kế trạng thái mở, cảnh báo đóng, khóa mềm, khóa cứng và quy trình mở lại kỳ.
4. Lập lịch khóa sổ liên phòng ban, thứ tự phụ thuộc và người chịu trách nhiệm.
5. Kiểm soát giao dịch đến muộn, bút toán điều chỉnh, tỷ giá, giao dịch liên công ty và đối soát subledger–GL.
6. Xây kịch bản UAT và tiêu chí nghiệm thu cho lịch tài chính, khóa/mở kỳ và cutover.

## 2. Các khái niệm cần phân biệt

| Khái niệm | Ý nghĩa | Ví dụ |
|---|---|---|
| **Calendar year** | Năm dương lịch từ tháng 1 đến tháng 12 | 01/01–31/12. |
| **Fiscal year** | Năm tài chính theo kỳ kế toán doanh nghiệp hoặc quy định áp dụng | Có thể trùng năm dương lịch hoặc bắt đầu ở tháng khác. |
| **Fiscal period** | Kỳ trong năm tài chính, thường là tháng hoặc kỳ 4-4-5 | P01, P02… P12. |
| **Posting period** | Khoảng thời gian được phép ghi sổ cho loại giao dịch/sổ/pháp nhân cụ thể | AP của VN01 mở P03, nhưng P02 đã khóa. |
| **Special/adjustment period** | Kỳ điều chỉnh dùng cho bút toán cuối năm hoặc điều chỉnh sau kỳ thường | Kỳ điều chỉnh riêng nếu ERP và chính sách hỗ trợ. |
| **Accounting ledger** | Sổ kế toán ghi nhận theo nguyên tắc hoặc mục đích báo cáo | Sổ chính và sổ quản trị/điều chỉnh theo thiết kế. |
| **Subledger** | Sổ chi tiết theo phân hệ, có tổng hợp vào GL | AP, AR, tài sản, tồn kho. |
| **Cut-off** | Quy tắc xác định giao dịch thuộc kỳ nào | Hàng đã nhận trước cuối kỳ nhưng hóa đơn đến sau. |
| **Close** | Chuỗi hoạt động kiểm tra, đối soát, điều chỉnh và khóa kỳ | Đóng AP, AR, kho, tài sản rồi GL. |
| **Reopen** | Cho phép ghi nhận có kiểm soát vào kỳ đã khóa | Mở lại P03 để sửa bút toán trọng yếu sau phê duyệt. |

**Fiscal period và posting period không phải lúc nào cũng là một khái niệm kỹ thuật duy nhất.** Một ERP có thể dùng lịch tài chính để xác định kỳ báo cáo, còn quyền post được kiểm soát theo pháp nhân, ledger, phân hệ, loại tài khoản hoặc nhóm giao dịch. Phải kiểm tra khả năng của phiên bản ERP dự kiến và xác định rõ cấp kiểm soát thực tế.

### Những ngày thường xuất hiện trên chứng từ

- **Document date:** ngày trên chứng từ gốc, ví dụ ngày hóa đơn nhà cung cấp.
- **Transaction/event date:** ngày sự kiện thực tế xảy ra, ví dụ ngày nhận hàng hoặc ngày hoàn tất dịch vụ.
- **Posting date:** ngày ghi nhận vào sổ ERP và thường quyết định kỳ hạch toán.
- **Tax date:** ngày tính thuế theo quy định/chính sách áp dụng, có thể khác posting date.
- **Due date:** ngày đến hạn thanh toán.
- **Exchange-rate date:** ngày xác định tỷ giá cho giao dịch hoặc đánh giá lại theo chính sách.

Không tự động lấy ngày hóa đơn làm posting date hoặc ngày giao hàng làm tax date cho mọi loại giao dịch. Chủ tài chính và chuyên gia thuế/pháp lý cần xác nhận quy tắc áp dụng; cấu hình ERP phải hỗ trợ các trường và kiểm soát tương ứng.

## 3. Thiết kế năm tài chính và lịch kỳ

### 3.1. Các mô hình lịch thường gặp

| Mô hình | Cấu trúc | Khi nào cân nhắc |
|---|---|---|
| **Năm tài chính trùng năm dương lịch** | Tháng 1–12 | Doanh nghiệp dùng chu kỳ báo cáo từ tháng 1 đến tháng 12. |
| **Năm tài chính lệch năm dương lịch** | Ví dụ tháng 4–tháng 3 năm sau | Doanh nghiệp có chu kỳ quản trị hoặc nghĩa vụ báo cáo được xác định theo lịch khác. |
| **Kỳ theo tháng** | 12 kỳ thường trong năm | Phổ biến khi báo cáo và khóa sổ theo tháng. |
| **Kỳ 13 / special period** | 12 kỳ hoạt động và một hoặc nhiều kỳ điều chỉnh | Chỉ dùng nếu ERP, chính sách và báo cáo hỗ trợ; cần quy tắc phân biệt điều chỉnh với hoạt động thường. |
| **Kỳ 4-4-5 hoặc 4-5-4** | Chia tuần theo chu kỳ bán lẻ | Phù hợp khi so sánh doanh thu theo tuần và ngày trong các chu kỳ tương đương. |
| **Kỳ ngắn/dài đặc biệt** | Kỳ đầu hoặc cuối năm không đủ tháng chuẩn | Khi thành lập, giải thể, đổi năm tài chính hoặc chuyển đổi theo quyết định được duyệt. |

Không chọn lịch chỉ vì ERP có mẫu cấu hình sẵn. Cần xác định yêu cầu kế toán, thuế, quản trị, hợp nhất, báo cáo so sánh và dữ liệu lịch sử. Nếu dùng lịch 4-4-5, có thể có năm 53 tuần; phải định nghĩa cách phân bổ tuần bổ sung và cách so sánh với năm trước.

### 3.2. Cấu trúc lịch phải được ghi thành dữ liệu

Một bản thiết kế lịch tài chính tối thiểu cần có:

| Thuộc tính | Nội dung |
|---|---|
| Calendar ID | Mã lịch ổn định, có version |
| Fiscal year start/end | Ngày bắt đầu và kết thúc năm tài chính |
| Period definition | Số kỳ, ngày bắt đầu/kết thúc, quy tắc kỳ đặc biệt |
| Period naming | Cách đặt tên năm/kỳ và quy tắc hiển thị |
| Entity/ledger scope | Pháp nhân và sổ kế toán áp dụng |
| Posting controls | Loại giao dịch/phân hệ được post vào kỳ |
| Time zone | Múi giờ dùng cho mốc thời gian và giao diện tích hợp |
| Holiday/business calendar | Ngày làm việc, ngày nghỉ, lịch ngân hàng hoặc vận hành |
| Comparative reporting | Quy tắc so sánh kỳ/năm trước và quy đổi kỳ |
| Owner/approver | Chủ lịch, người phê duyệt thay đổi |
| Effective date | Ngày bắt đầu áp dụng và lịch sử phiên bản |

### 3.3. Một lịch hay nhiều lịch?

Doanh nghiệp nhiều pháp nhân có thể dùng chung lịch tài chính hoặc có lịch khác nhau. Quyết định cần xét:

- Nghĩa vụ báo cáo và chu kỳ tài chính của từng pháp nhân.
- Cách hợp nhất báo cáo tập đoàn theo kỳ chung.
- Khả năng ERP gán nhiều fiscal year variant/period calendar theo company code hoặc ledger.
- Khác biệt về lịch nghỉ, ngày ngân hàng, múi giờ và thời điểm cut-off.
- Tác động tới giao dịch liên công ty, tỷ giá, báo cáo và khóa sổ.
- Khả năng chạy song song lịch địa phương và lịch quản trị nếu cần.

**Ví dụ giả định:** VN01 và VN02 sử dụng năm tài chính 01/01–31/12, còn SG01 dùng chu kỳ quản trị nội bộ 01/04–31/03. Tại ngày 31/12/2026, VN01/VN02 ở kỳ cuối năm theo lịch của mình; SG01 đang ở kỳ tháng 12 trong năm tài chính 01/04/2026–31/03/2027. Tập đoàn vẫn có thể cần báo cáo quản trị tháng 12 theo lịch chung. Thiết kế phải xác định rõ mapping kỳ địa phương sang kỳ hợp nhất, cách lấy số dư và cách xử lý giao dịch liên công ty. Đây chỉ là ví dụ thiết kế; lịch pháp định và nghĩa vụ thuế của từng pháp nhân phải được chuyên gia có thẩm quyền xác nhận.

Không được giả định việc một ERP hỗ trợ nhiều company code đồng nghĩa hỗ trợ mọi cách kết hợp lịch, ledger và kỳ điều chỉnh. Cần demo trên phiên bản/edition thực tế, kiểm tra giới hạn và xác định nếu cần workaround hay tách instance.

## 4. Quan hệ giữa pháp nhân, sổ kế toán và kỳ hạch toán

Trong mô hình nhiều đơn vị, cần quyết định **kỳ nào được mở cho ai và loại giao dịch nào**. Có thể cùng ngày lịch nhưng trạng thái posting khác nhau giữa các pháp nhân hoặc phân hệ.

| Chiều kiểm soát | Câu hỏi thiết kế |
|---|---|
| Legal entity/company code | Pháp nhân nào chịu trách nhiệm ghi sổ? |
| Ledger | Sổ chính, sổ quản trị hoặc sổ điều chỉnh có dùng cùng kỳ? |
| Fiscal calendar | Năm và kỳ nào áp dụng cho pháp nhân/sổ? |
| Subledger/module | AP, AR, kho, tài sản, ngân hàng, payroll được đóng độc lập hay theo nhóm? |
| Account type/range | Có cho phép mở một số nhóm tài khoản trong khi nhóm khác khóa? |
| User/role | Ai được post, ai được mở kỳ, ai được phê duyệt ngoại lệ? |
| Transaction origin | Giao dịch từ UI, API, batch, mobile hoặc hệ thống vệ tinh có chịu cùng kiểm soát? |
| Reporting scope | Báo cáo pháp nhân và báo cáo tập đoàn lấy kỳ theo quy tắc nào? |

Một kỳ GL đã khóa không có nghĩa mọi phân hệ đều đã đóng; ngược lại, đóng AP hoặc kho chưa chắc đã ngăn một interface gửi bút toán trực tiếp vào GL nếu thiết kế quyền và tích hợp không đúng. Vì vậy, phải xác nhận **đường ghi sổ thực tế** và kiểm tra cả giao dịch thủ công lẫn giao dịch tự động.

### Ma trận posting period mẫu

| Pháp nhân | Phân hệ | Kỳ P03 | Kỳ P02 | Người mở ngoại lệ |
|---|---|---|---|---|
| VN01 | AP | Open | Closed | Controller VN01 theo ủy quyền |
| VN01 | AR | Open | Closed | Controller VN01 theo ủy quyền |
| VN01 | Inventory | Warning/soft close | Closed | Kế toán kho + controller |
| VN01 | GL | Open | Closed | Kế toán trưởng VN01 |
| VN02 | AP | Open | Closed | Controller VN02 theo ủy quyền |
| VN02 | Manufacturing/Inventory | Open | Closed | Controller VN02 + chủ sản xuất |
| SG01 | AP | Open theo lịch SG01 | Closed theo lịch SG01 | Finance controller SG01 |
| SG01 | GL | Open theo lịch SG01 | Closed theo lịch SG01 | Finance controller SG01 |

Các trạng thái trong bảng chỉ minh họa. Cấu hình thực tế cần định nghĩa chính xác các nhãn `Warning`, `Soft close`, `Open` và `Closed` theo hành vi hệ thống; không dùng một nhãn giống nhau nếu quyền post khác nhau.

## 5. Quy tắc xác định kỳ cho giao dịch

Một giao dịch cần có quy tắc rõ để xác định kỳ, nhất là khi ngày chứng từ và ngày ghi sổ nằm ở hai kỳ khác nhau.

### 5.1. Các trường hợp cần quy định

| Tình huống | Câu hỏi cần quyết định |
|---|---|
| Hóa đơn đến sau khi hàng đã nhận | Có ghi nhận hàng nhận chưa hóa đơn/GR-IR trong kỳ nhận không? Hóa đơn đến sau xử lý thế nào? |
| Hàng xuất cuối ngày nhưng WMS gửi xác nhận muộn | Dựa vào event timestamp hay thời điểm ERP post? Có cửa sổ cut-off và đối soát? |
| Hóa đơn dịch vụ có ngày chứng từ tháng trước | Kỳ nào được phép post? Có yêu cầu accrual/điều chỉnh không? |
| Thanh toán ngân hàng qua đêm | Ngày giá trị ngân hàng và ngày ghi sổ ERP khác nhau xử lý ra sao? |
| Giao dịch ngoại tệ | Dùng tỷ giá ngày nào; đánh giá lại cuối kỳ theo quy tắc nào? |
| Giao dịch API nhận sau khi kỳ đã khóa | Chặn, đưa vào hàng đợi, chuyển kỳ tiếp theo hay xin mở lại? |
| Đơn hàng/phiếu kho mở tại cutover | Chuyển trạng thái nào, hệ thống nào là nguồn có thẩm quyền? |

### 5.2. Nguyên tắc cut-off

Cut-off phải phản ánh thời điểm quyền sở hữu, cung cấp dịch vụ hoặc sự kiện kinh tế theo chính sách kế toán đã được phê duyệt. Không tự lấy thời điểm nhập dữ liệu vào ERP làm bằng chứng duy nhất cho kỳ kế toán.

Ví dụ, kho đã nhận hàng ngày cuối tháng nhưng hóa đơn nhà cung cấp tới vào tháng sau. Nếu chính sách yêu cầu ghi nhận hàng nhận và nghĩa vụ tương ứng trong kỳ nhận, ERP cần hỗ trợ phiếu nhận và tài khoản hàng nhận chưa có hóa đơn; khi hóa đơn đến, hệ thống đối chiếu và xử lý chênh lệch. Cách hạch toán, thuế và chứng từ áp dụng phải được kế toán/chuyên gia liên quan phê duyệt.

### 5.3. Giao dịch đến muộn

Khi giao dịch đến sau khi kỳ đóng:

1. Kiểm tra ngày sự kiện, ngày chứng từ, ngày post, pháp nhân, sổ và trạng thái kỳ.
2. Kiểm tra giao dịch đã được ghi nhận ở nguồn khác, accrual hoặc hệ thống vệ tinh chưa.
3. Phân loại nguyên nhân: dữ liệu đến muộn, interface lỗi, chứng từ nhận muộn, người dùng nhập muộn hay sửa sai.
4. Áp dụng quy tắc đã duyệt: kỳ hiện tại, điều chỉnh kỳ trước, mở lại kỳ hoặc ghi nhận vào tài khoản chờ xử lý.
5. Lưu lý do, người phê duyệt, ảnh hưởng số dư/báo cáo và bằng chứng đối soát.

Không tự động đẩy mọi giao dịch lỗi sang kỳ hiện tại chỉ để thông điệp được post. Việc đó có thể làm sai cut-off và báo cáo. Cũng không tự mở kỳ trước chỉ vì người dùng nhập chậm.

## 6. Trạng thái kỳ và cơ chế khóa

Một quy trình close có thể dùng nhiều trạng thái. Tên gọi khác nhau theo ERP; phải mô tả bằng hành vi quyền cụ thể.

| Trạng thái | Hành vi dự kiến | Dùng khi |
|---|---|---|
| **Open** | Giao dịch được post theo quyền và loại giao dịch được phép | Trong kỳ hoạt động bình thường |
| **Warning / pre-close** | Cảnh báo ngày gần đóng, giao dịch bất thường hoặc chứng từ treo; vẫn cho post theo chính sách | Chuẩn bị cut-off |
| **Soft close** | Hạn chế một số nhóm giao dịch hoặc yêu cầu duyệt bổ sung; có thể còn giao dịch cuối kỳ được phép | Đóng phân hệ từng bước |
| **Closed** | Chặn post thông thường vào kỳ; chỉ ngoại lệ qua quy trình có thẩm quyền nếu hệ thống hỗ trợ | Sau đối soát và sign-off |
| **Reopened** | Kỳ được mở lại trong phạm vi, thời hạn và người dùng được phê duyệt | Điều chỉnh sau khóa |
| **Locked permanently / archived** | Không cho thay đổi theo chính sách, giữ dữ liệu tra cứu/audit | Sau khi hoàn tất yêu cầu lưu trữ và kiểm soát |

Không phải ERP nào cũng có đầy đủ trạng thái riêng. Nếu chỉ có Open/Closed, có thể quản lý cảnh báo và soft close qua workflow, role hoặc lịch tác vụ. Phải thử hành vi thật, nhất là khi một kỳ đã đóng ở GL nhưng còn mở ở AP hoặc kho.

### 6.1. Khóa theo từng phân hệ

| Phân hệ | Điều kiện trước khi khóa | Giao dịch cần rà |
|---|---|---|
| Mua hàng/AP | Nhận hàng, hóa đơn, credit note, GR/IR và PO mở đã được xử lý | Hóa đơn chưa match, receipt chưa invoice, invoice chưa post |
| Bán hàng/AR | Giao hàng, hóa đơn, credit note, thu tiền và công nợ đã đối chiếu | Shipment chưa invoice, invoice lỗi, receipt chưa phân bổ |
| Kho | Movement, transfer, kiểm kê, valuation và hàng đang chuyển đã đối soát | Phiếu kho treo, tồn âm, lô/serial, in-transit |
| Sản xuất | Consumption, WIP, thành phẩm, scrap và variance đã ghi nhận | Lệnh mở, tiêu hao thiếu, thành phẩm chưa post |
| Tài sản cố định | Capitalization, depreciation, disposal và transfer hoàn tất | Tài sản chờ ghi tăng, khấu hao thiếu, thanh lý treo |
| Ngân hàng/tiền mặt | Bank statement, payment, receipt và reconciliation hoàn tất | Giao dịch chưa match, phí ngân hàng, giá trị ngày |
| Payroll | Bảng lương được duyệt và bút toán đã post | Điều chỉnh lương, khoản trích, thanh toán |
| GL | Subledger đã đóng, journal, accrual, FX, intercompany đã xử lý | Journal chưa duyệt, suspense, trial balance lệch |

### 6.2. Khóa mềm và khóa cứng

**Soft close** có thể cho phép một số vai trò ghi nhận giao dịch còn thiếu trong giới hạn, đồng thời cảnh báo hoặc yêu cầu phê duyệt. **Hard close** chặn post thông thường vào kỳ. Một số doanh nghiệp dùng soft close để đóng dần phân hệ rồi hard close GL sau khi hoàn tất đối soát.

Nếu soft close cho phép ghi sổ, cần xác định:

- Loại giao dịch nào còn được phép?
- Role nào được post và ngưỡng giá trị nào?
- Có cần lý do và người duyệt?
- Giao dịch được ghi vào kỳ hiện tại hay kỳ tiếp theo?
- Báo cáo nào phải chạy lại nếu phát sinh sau lần đối soát?
- Ai được phép chuyển sang hard close?

Không gọi một kỳ là “đã đóng” trong báo cáo nếu vẫn có user hoặc interface post bình thường mà không có kiểm soát.

## 7. Quy trình khóa sổ cuối kỳ liên phòng ban

Khóa kỳ không phải một nút bấm ở kế toán tổng hợp. Nó là chuỗi hoạt động liên quan đến nhiều chủ quy trình và phụ thuộc theo thứ tự.

### 7.1. Trước ngày cuối kỳ

- Phát hành lịch close calendar, mốc cut-off, người trực và thời hạn nộp chứng từ.
- Nhắc các bộ phận xử lý PO/SO, receipt, shipment, invoice, payment và giao dịch mở.
- Rà quyền người dùng, lịch batch, interface và các thay đổi hệ thống gần ngày khóa.
- Chuẩn bị danh sách accrual, hàng nhận chưa hóa đơn, doanh thu chưa lập hóa đơn và chi phí trả trước nếu thuộc chính sách.
- Xác định lịch kiểm kê, khóa giao dịch kho hoặc snapshot theo vị trí.
- Xác nhận tỷ giá, bảng lương, dữ liệu ngân hàng và đầu vào từ hệ thống ngoài.

### 7.2. Tại thời điểm cut-off

1. Ghi nhận mốc thời gian và múi giờ thống nhất cho từng pháp nhân.
2. Kiểm soát receipt, shipment, movement, service completion và các sự kiện kinh tế đến sát cuối kỳ.
3. Đảm bảo thông điệp tích hợp đã được nhận, xử lý hoặc đưa vào queue có owner.
4. Chụp báo cáo giao dịch mở, hàng đang chuyển, tồn kho và chứng từ chưa post.
5. Thông báo trạng thái soft close và hạn xử lý ngoại lệ.

### 7.3. Sau ngày cuối kỳ

1. Đóng/hoàn tất các giao dịch AP, AR, kho, sản xuất, tài sản, payroll và ngân hàng theo lịch.
2. Đối chiếu subledger với GL; xử lý chênh lệch và bút toán treo.
3. Ghi accrual, deferral, depreciation, FX revaluation và điều chỉnh theo chính sách được duyệt.
4. Đối chiếu giao dịch liên công ty và xác nhận hai đầu.
5. Chạy trial balance, báo cáo quản trị và báo cáo tài chính theo phạm vi.
6. Chủ quy trình/kế toán xác nhận; controller hoặc kế toán trưởng phê duyệt khóa.
7. Đóng kỳ theo phân hệ, sau đó khóa GL hoặc bước cuối theo cấu hình.
8. Lưu evidence, báo cáo ngoại lệ, log và biên bản sign-off.

### 7.4. Sau khi khóa

- Theo dõi giao dịch bị chặn hoặc đến muộn; phân loại và chuyển qua quy trình ngoại lệ.
- Đảm bảo interface không âm thầm retry vào kỳ đã khóa.
- Nếu có reopen, chạy lại báo cáo/đối soát bị ảnh hưởng và phát hành phiên bản báo cáo điều chỉnh.
- Lưu biên bản close, người ký, timestamp, số liệu và danh sách ngoại lệ còn mở.

## 8. Mẫu close calendar và quan hệ phụ thuộc

### 8.1. Lịch mẫu theo ngày làm việc

Ví dụ dưới đây giả định ngày cuối tháng là D0. Các ngày D+N là ngày làm việc sau D0; lịch thật phải xét cuối tuần, ngày nghỉ, múi giờ và lịch từng pháp nhân.

| Mốc | Hoạt động | Owner chính | Điều kiện hoàn tất |
|---|---|---|---|
| D−5 đến D−2 | Gửi thông báo close, rà giao dịch mở, chuẩn bị accrual và lịch batch | PMO tài chính/controller | Close checklist và owner được xác nhận |
| D0 | Cut-off giao dịch, chụp snapshot, kiểm soát kho và interface | Kho, mua/bán, IT | Mốc thời gian, queue và chứng từ treo có báo cáo |
| D+1 | Hoàn tất receipt/shipment/invoice/payment trong phạm vi cho phép | AP, AR, kho, bán hàng | Các giao dịch hợp lệ đã post hoặc có ngoại lệ |
| D+2 | Đóng AP/AR, đối soát GR/IR, bank và tồn kho | Kế toán phân hệ | Báo cáo đối chiếu và danh sách chênh lệch |
| D+3 | Đóng tài sản, payroll, sản xuất; ghi accrual/FX theo chính sách | Kế toán tài sản, HR, sản xuất, GL | Bút toán được duyệt và subledger đủ điều kiện |
| D+4 | Đối soát intercompany, GL và trial balance | Controller các pháp nhân | Hai đầu giao dịch khớp hoặc có ngoại lệ được ghi |
| D+5 | Báo cáo, review, sign-off và hard close | Kế toán trưởng/controller | Biên bản close, báo cáo phiên bản chính thức |
| D+6 | Xử lý ticket sau khóa và công bố kết quả | Finance operations | Ngoại lệ có owner, kỳ xử lý và trạng thái |

Các mốc này là ví dụ quản trị, không phải thời hạn chuẩn ngành hoặc thời hạn luật định. Doanh nghiệp phải xác nhận năng lực nhân sự, khối lượng, SLA ngân hàng, yêu cầu báo cáo và chính sách kế toán.

### 8.2. Mạng phụ thuộc close

```mermaid
flowchart TD
    A[Cut-off và snapshot] --> B[Hoàn tất AP / AR / kho / sản xuất]
    B --> C[Đối soát subledger và GR/IR]
    B --> D[Payroll / tài sản / ngân hàng]
    C --> E[Accrual, depreciation, FX và điều chỉnh]
    D --> E
    E --> F[Đối soát intercompany]
    F --> G[Trial balance và review GL]
    G --> H[Controller sign-off]
    H --> I[Hard close]
    I --> J[Báo cáo chính thức và lưu hồ sơ]
```

Thứ tự thực tế có thể thay đổi theo kiến trúc và chính sách. Ví dụ, một số bút toán intercompany được post trước khi đóng subledger; một số hệ thống chạy FX revaluation theo từng sổ. Điều quan trọng là ghi rõ **tiền nhiệm, đầu ra và điều kiện pass** của từng hoạt động, tránh khóa GL trước khi các phân hệ còn giao dịch chưa đối soát.

## 9. Đối soát subledger–GL và các bút toán cuối kỳ

### 9.1. Vì sao cần đối soát?

AP, AR, kho và tài sản có thể giữ số liệu chi tiết trong phân hệ rồi tổng hợp vào GL. Nếu một giao dịch post vào subledger nhưng interface sang GL lỗi, hoặc bút toán GL được nhập tay không có tham chiếu, hai lớp số liệu sẽ lệch.

Đối soát phải xem:

- Số dư đầu kỳ, phát sinh Nợ/Có và số dư cuối kỳ theo cùng phạm vi.
- Pháp nhân, sổ, đồng tiền, kỳ và tài khoản.
- Giao dịch chưa post, post lỗi, post trùng hoặc ghi sai kỳ.
- Chứng từ điều chỉnh và tài khoản clearing/suspense.
- Các khác biệt được giải thích, có owner, hạn và phê duyệt.

### 9.2. Các điểm đối soát thường gặp

| Đối soát | So sánh | Ngoại lệ cần tìm |
|---|---|---|
| AP–GL | Tổng công nợ phải trả theo nhà cung cấp với tài khoản kiểm soát AP | Invoice/credit note chưa post, journal tay, interface lỗi |
| AR–GL | Tổng công nợ phải thu với tài khoản kiểm soát AR | Receipt chưa phân bổ, invoice lỗi, write-off |
| Inventory–GL | Giá trị tồn theo kho/nhóm hàng với tài khoản hàng tồn | Movement treo, định giá, hàng đang chuyển, posting sai kỳ |
| FA–GL | Nguyên giá, khấu hao lũy kế và giá trị còn lại với GL | Asset chưa capitalization, depreciation lỗi |
| Bank–GL | Bank statement, payment/receipt và số dư tiền | Giao dịch chưa match, phí ngân hàng, giá trị ngày |
| Payroll–GL | Tổng lương, khoản khấu trừ, chi phí và phải trả | Batch payroll lỗi, điều chỉnh ngoài kỳ |
| Intercompany | Phải thu/phải trả, doanh thu/chi phí hai pháp nhân | Khác ngày, tiền tệ, mã đối tác, thiếu một đầu |

### 9.3. Bút toán điều chỉnh và kỳ đặc biệt

Cuối kỳ có thể cần accrual, deferral, depreciation, FX revaluation, phân bổ chi phí, dự phòng hoặc điều chỉnh kiểm toán. Mỗi loại phải có:

- Chính sách và căn cứ nghiệp vụ/kế toán được duyệt.
- Người lập, người review và người phê duyệt.
- Tài khoản, pháp nhân, sổ, kỳ và ngày hiệu lực.
- Tính toán, nguồn dữ liệu, chứng từ tham chiếu và bằng chứng.
- Quy tắc đảo bút toán kỳ sau nếu áp dụng.

Một số ERP hỗ trợ kỳ điều chỉnh (special period) tách bút toán cuối năm khỏi kỳ hoạt động thông thường. Nếu dùng, phải xác nhận kỳ đó có xuất hiện trong báo cáo, cách mapping lên group reporting và quyền post. Không tạo “kỳ 13” chỉ để né quy trình mở lại kỳ nếu hệ thống/chính sách không hỗ trợ hoặc không có kiểm soát tương ứng.

## 10. Khóa kỳ theo phân hệ và kiểm soát giao dịch tự động

Đóng kỳ cần ngăn cả người dùng lẫn hệ thống tích hợp ghi sai kỳ.

### 10.1. Đường giao dịch phải kiểm thử

- Người dùng nhập trực tiếp trên ERP.
- API từ CRM, WMS, MES, HRM hoặc cổng hóa đơn.
- Batch/job chạy theo lịch.
- Mobile/offline client đồng bộ muộn.
- Bút toán tự động từ subledger sang GL.
- Tác vụ quản trị, import file và công cụ sửa dữ liệu được cấp quyền đặc biệt.

### 10.2. Xử lý interface khi kỳ đã khóa

Khi một thông điệp có posting date thuộc kỳ đã đóng:

1. Kiểm tra message ID/correlation ID và trạng thái đã post để tránh tạo trùng.
2. Trả lỗi có mã rõ ràng hoặc đưa vào queue ngoại lệ theo thiết kế.
3. Ghi pháp nhân, kỳ, posting date, loại giao dịch và nguyên nhân bị chặn.
4. Gán owner nghiệp vụ quyết định kỳ xử lý; đội tích hợp không tự sửa ngày để thông điệp qua.
5. Sau khi có quyết định, xử lý theo kỳ hiện tại, điều chỉnh hoặc reopen được duyệt.
6. Phát lại có kiểm soát, đối soát nguồn–đích và đóng ticket bằng bằng chứng.

**Không dùng tài khoản service có quyền mở mọi kỳ** chỉ để tránh lỗi giao diện. Service account nên có quyền tối thiểu; quyền mở kỳ phải được thực hiện qua workflow có người phê duyệt và audit riêng.

## 11. Mở lại kỳ: ngoại lệ có kiểm soát

Mở lại kỳ có thể cần thiết khi phát hiện sai sót trọng yếu, giao dịch bị post sai, interface trễ, điều chỉnh kiểm toán hoặc dữ liệu chưa được ghi nhận đúng. Tuy nhiên, reopen có thể làm thay đổi báo cáo đã phát hành, ảnh hưởng hợp nhất và kéo theo nhiều đối soát phải chạy lại.

### 11.1. Điều kiện yêu cầu mở lại

Yêu cầu reopen phải nêu:

- Pháp nhân, ledger, phân hệ/tài khoản và kỳ cần mở.
- Chứng từ/giao dịch và số tiền/số lượng liên quan.
- Nguyên nhân, thời điểm phát hiện và vì sao không xử lý ở kỳ hiện tại.
- Ảnh hưởng tới báo cáo, thuế, đối soát, intercompany và báo cáo đã gửi.
- Phạm vi người dùng/loại giao dịch được phép post.
- Thời hạn mở, người thao tác, người review và người phê duyệt.
- Kế hoạch chạy lại báo cáo, đối soát và khóa lại kỳ.

### 11.2. Quy trình reopen

1. Người đề nghị lập ticket/biên bản, đính kèm chứng từ và phân tích tác động.
2. Controller/kế toán trưởng của pháp nhân kiểm tra căn cứ và kỳ liên quan.
3. Tài chính tập đoàn, kiểm soát nội bộ, thuế hoặc cấp có thẩm quyền tham gia nếu ảnh hưởng báo cáo/hợp nhất/nghĩa vụ áp dụng.
4. Người được ủy quyền phê duyệt phạm vi, thời hạn, role và loại giao dịch.
5. Quản trị ERP mở đúng kỳ/phân hệ trong thời hạn; ghi audit trước/sau.
6. Người thực hiện post đúng chứng từ; người khác review và đối chiếu.
7. Chạy lại subledger–GL, trial balance, báo cáo và đối soát liên quan.
8. Controller ký xác nhận; khóa lại kỳ, lưu log và phát hành phiên bản báo cáo điều chỉnh nếu cần.

### 11.3. Các kiểm soát không thể bỏ

- Người yêu cầu không tự phê duyệt; người thao tác mở kỳ không tự duyệt bút toán.
- Phạm vi mở tối thiểu: đúng pháp nhân, kỳ, phân hệ và thời gian.
- Không mở rộng quyền post sang mọi tài khoản nếu chỉ cần một loại bút toán.
- Theo dõi mọi giao dịch phát sinh trong cửa sổ reopen.
- Chụp số liệu trước/sau, ghi lý do và liên kết báo cáo đã thay đổi.
- Khóa lại ngay khi hoàn tất, không để kỳ mở vô thời hạn.

### 11.4. Khi nào không nên reopen?

Nếu giao dịch có thể được ghi nhận đúng trong kỳ hiện tại theo chính sách, không ảnh hưởng trọng yếu tới cut-off và báo cáo kỳ trước, có thể không cần mở lại. Nếu báo cáo đã phát hành hoặc nghĩa vụ báo cáo đã hoàn thành, phải xác định liệu có cần điều chỉnh/báo cáo lại theo quy định và chính sách được áp dụng. Đây là quyết định của tài chính và chuyên gia có thẩm quyền, không phải lựa chọn kỹ thuật của quản trị viên ERP.

## 12. Vai trò và ma trận trách nhiệm trong close calendar

| Vai trò | Trách nhiệm |
|---|---|
| Chủ quy trình mua/bán/kho/sản xuất | Hoàn tất giao dịch, xác nhận cut-off, giải quyết chứng từ mở |
| Kế toán phân hệ (AP/AR/Inventory/FA/Payroll) | Đối soát chi tiết, lập bút toán, xác nhận subledger |
| Kế toán tổng hợp/GL accountant | Journal, accrual, FX, trial balance và báo cáo GL |
| Controller/kế toán trưởng pháp nhân | Điều phối close, review, ký số liệu và quyết định reopen theo thẩm quyền |
| Group finance/consolidation | Mapping kỳ, intercompany, hợp nhất và báo cáo tập đoàn |
| IT/application support | Quản lý lịch batch, quyền, môi trường, log và xử lý lỗi |
| Integration owner | Theo dõi queue, retry, reconciliation và giao dịch đến muộn |
| Data owner | Xác nhận master data, mapping và số liệu chuyển đổi |
| Internal control/audit | Thẩm định kiểm soát, quyền, bằng chứng và ngoại lệ theo chức năng |
| PMO | Theo dõi mốc, phụ thuộc, blocker và escalation |

### RACI minh họa cho khóa kỳ

Ký hiệu: **R** = thực hiện; **A** = chịu trách nhiệm cuối cùng; **C** = tham vấn; **I** = được thông báo. Mỗi hoạt động có một A theo giả định mẫu; dự án phải thay bằng vai trò/người được ủy quyền thực tế.

| Hoạt động | Process owner | Kế toán phân hệ | Controller | IT/Integration | Group finance |
|---|:---:|:---:|:---:|:---:|:---:|
| Phát hành close calendar | C | C | A/R | I | C |
| Hoàn tất giao dịch nghiệp vụ | A | R | I | C | I |
| Đóng AP/AR/kho/tài sản | C | R | A | C | I |
| Đối soát subledger–GL | C | R | A | C | I |
| Đối soát intercompany | C | R | A | C | R |
| Phê duyệt journal điều chỉnh | C | R | A | I | C |
| Thực hiện hard close | I | C | A | R | I |
| Đề nghị reopen | R | R | A | C | C |
| Thao tác mở kỳ được duyệt | I | I | A | R | I |
| Xác nhận báo cáo hợp nhất | I | C | C | I | A/R |

Không gộp quyền phê duyệt reopen với quyền thao tác kỹ thuật. Nếu một người kiêm nhiều vai trò do quy mô nhỏ, cần có kiểm soát bù và người review độc lập được phê duyệt.

## 13. Thiết kế close calendar trong blueprint và SOW

Trong blueprint cần mô tả:

- Lịch tài chính theo pháp nhân/ledger và cách mapping kỳ địa phương sang kỳ tập đoàn.
- Quy tắc posting date, cut-off, kỳ điều chỉnh và giao dịch đến muộn.
- Trạng thái kỳ và hành vi post theo phân hệ, account type, role và interface.
- Chuỗi close, tiền nhiệm, mốc sign-off, người chịu trách nhiệm.
- Bút toán cuối kỳ, accrual, FX, depreciation, intercompany và đối soát.
- Quy trình reopen, audit, quyền đặc biệt và cách phát hành lại báo cáo.
- NFR liên quan thời gian chạy batch, hiệu năng close và lưu trữ bằng chứng.

SOW/đặc tả triển khai cần định lượng deliverable: cấu hình calendar, posting period variants, close cockpit/checklist, workflow reopen, interface behavior, báo cáo đối soát, test case, tài liệu vận hành và đào tạo. Ghi rõ dữ liệu đầu vào do khách hàng cung cấp, người phê duyệt quy tắc kế toán, phạm vi pháp nhân và tiêu chí nghiệm thu.

### Quyết định fit-gap cần ghi

| Câu hỏi | Kết quả cần có |
|---|---|
| ERP có hỗ trợ nhiều fiscal year variant theo pháp nhân/ledger không? | Bằng chứng trên phiên bản dự kiến và giới hạn đã xác nhận |
| Có khóa riêng theo AP/AR/Inventory/GL không? | Ma trận phạm vi khóa và quyền post |
| Có thể cho phép một số tài khoản/loại giao dịch trong kỳ đã soft close? | Demo hành vi và quyền |
| Special period được hỗ trợ ra sao? | Cách tạo, post, báo cáo và mapping hợp nhất |
| Interface có bị chặn khi kỳ đóng? | Test API/batch và queue/replay |
| Có audit trail cho reopen? | Log người yêu cầu/duyệt/thao tác, thời gian, chứng từ |
| Close cockpit có thể theo dõi phụ thuộc? | Danh sách task, trạng thái, owner, evidence |

Không coi một checkbox “period close” trong demo là bằng chứng đủ. Phải kiểm thử các giao dịch thật qua UI, API, batch, subledger và GL.

## 14. Migration lịch tài chính và cutover

Chuyển ERP cần xử lý cả cấu trúc lịch lẫn trạng thái kỳ và dữ liệu lịch sử.

### 14.1. Dữ liệu cần chuẩn bị

- Fiscal year variant, period start/end và special periods.
- Mapping kỳ hệ thống cũ sang kỳ ERP mới theo pháp nhân/sổ.
- Số dư đầu kỳ, số dư lũy kế, retained earnings và tài khoản chuyển tiếp theo thiết kế.
- AP/AR open items, tài sản, tồn kho, WIP và giao dịch đang mở.
- Chứng từ đã post nhưng chưa đối soát; hàng nhận chưa hóa đơn; shipment chưa invoice.
- Tỷ giá, đồng tiền, lịch hiệu lực và dữ liệu so sánh nếu thuộc phạm vi.
- Kỳ đã khóa, kỳ còn mở, kỳ lịch sử chỉ tra cứu và quyền truy cập.

### 14.2. Các bước chuyển đổi

1. Chốt ngày cutover và kỳ đầu tiên ghi sổ trên ERP mới cho từng pháp nhân.
2. Lập mapping kỳ cũ–mới, kiểm tra ngày đầu/cuối kỳ và trường hợp năm tài chính lệch.
3. Chạy thử số dư, open items và giao dịch phát sinh gần cutover.
4. Đối chiếu số dư GL với subledger, số lượng và giá trị tồn kho, tài sản và intercompany.
5. Xác định hệ thống nào là nguồn có thẩm quyền cho giao dịch dở dang và thông điệp đến muộn.
6. Thiết lập kỳ đầu, quyền post, close calendar và lịch batch trên ERP mới.
7. Chạy smoke test: post giao dịch, khóa kỳ thử, thử giao dịch bị chặn và kiểm tra audit.
8. Ký biên bản số dư/kỳ và quyết định go/no-go theo từng pháp nhân.

Không mặc định kỳ đầu trên ERP mới phải mở toàn bộ tháng hoặc năm nếu doanh nghiệp cutover giữa kỳ. Có thể cần mở kỳ chuyển tiếp ngắn, ghi số dư tại mốc xác định và giữ hệ thống cũ tra cứu; mọi lựa chọn phải có mapping, đối soát và người ký.

### 14.3. Các rủi ro cutover

| Rủi ro | Hệ quả | Kiểm soát |
|---|---|---|
| Mapping kỳ sai | Giao dịch ghi sai tháng/năm tài chính | Test biên kỳ và ngày đầu/cuối năm |
| Số dư mở không khớp | Báo cáo và subledger lệch ngay ngày đầu | Đối soát theo tài khoản, pháp nhân, đối tượng |
| Open item bị chuyển thiếu/trùng | Công nợ hoặc thanh toán sai | Khóa nguồn, ID tham chiếu, số lượng và giá trị |
| Interface vẫn gửi kỳ cũ | Giao dịch bị chặn hoặc chuyển kỳ sai | Cut-off API, queue và replay có kiểm soát |
| Kỳ đã khóa nhưng quyền service còn mở | Giao dịch tự động post ngoài kiểm soát | Least privilege, negative test, audit |
| Khác múi giờ | Sự kiện cuối ngày rơi sang ngày/kỳ khác | Quy định timezone, timestamp và cut-off |

## 15. Kịch bản SIT/UAT cho lịch tài chính và khóa/mở kỳ

### 15.1. Bộ test cốt lõi

| ID | Kịch bản | Kết quả mong đợi |
|---|---|---|
| FIN-CAL-01 | Tạo giao dịch ở ngày đầu và cuối kỳ | ERP xác định đúng fiscal year/period theo pháp nhân |
| FIN-CAL-02 | Hai pháp nhân dùng lịch khác nhau | Cùng một ngày được gán đúng kỳ của từng pháp nhân và kỳ group |
| FIN-CAL-03 | Ngày chứng từ khác posting date | Kỳ post theo quy tắc được duyệt; lưu đủ các ngày |
| FIN-CLOSE-01 | Đóng AP trong khi AR còn mở | AP bị chặn theo policy; AR vẫn xử lý theo quyền/kỳ riêng |
| FIN-CLOSE-02 | Hard close GL | Người dùng thường và API không post được vào kỳ đã khóa |
| FIN-CLOSE-03 | Soft close với role ngoại lệ | Chỉ loại giao dịch/role được phép mới post; có audit và cảnh báo |
| FIN-CLOSE-04 | Giao dịch WMS gửi sau cut-off | Queue hoặc từ chối có mã lỗi; không tự đổi ngày post |
| FIN-CLOSE-05 | Subledger lệch GL | Close checklist không cho sign-off hoặc yêu cầu ngoại lệ có phê duyệt |
| FIN-CLOSE-06 | Giao dịch liên công ty một đầu chưa post | Báo cáo nhận diện mismatch; không xác nhận khớp |
| FIN-REOPEN-01 | Người dùng thường đề nghị mở kỳ | Chỉ tạo yêu cầu; không tự mở kỳ |
| FIN-REOPEN-02 | Reopen được phê duyệt có giới hạn | Chỉ đúng kỳ/phân hệ/role/thời gian được mở; log đầy đủ |
| FIN-REOPEN-03 | Hết thời hạn reopen | Kỳ tự khóa lại hoặc được khóa theo runbook; giao dịch sau đó bị chặn |
| FIN-REOPEN-04 | Bút toán sau reopen | Có người lập, reviewer, tham chiếu, đối soát lại và báo cáo phiên bản mới |
| FIN-MIG-01 | Chuyển số dư và open items qua năm tài chính | Tổng số dư và kỳ đúng, tham chiếu nguồn giữ được |
| FIN-MIG-02 | Chuyển giữa kỳ | Ngày cutover, kỳ chuyển tiếp, giao dịch mở và delta load đối soát |
| FIN-OPS-01 | Chạy close checklist và batch đồng thời | Trạng thái, lỗi, owner và thời gian thực hiện được lưu |

### 15.2. Test case chi tiết: giao dịch đến sau khi hard close

**Tiền điều kiện:** VN01 đã khóa kỳ P03; AP, GL và interface posting bị kiểm soát theo cấu hình. Một hóa đơn có document date thuộc P03 được nhận từ cổng hóa đơn vào ngày làm việc sau khi khóa.

1. Gửi hóa đơn qua API với message ID duy nhất và posting date thuộc P03.
2. Xác nhận API trả trạng thái bị chặn hoặc queued theo thiết kế; không tạo bút toán trong P03.
3. Gửi lại cùng message ID để kiểm tra chống ghi trùng.
4. Xác nhận có ticket/queue chứa pháp nhân, kỳ, chứng từ, lỗi và owner.
5. Chủ AP/controller quyết định ghi kỳ hiện tại, tạo điều chỉnh hoặc đề nghị reopen theo chính sách.
6. Nếu reopen, kiểm tra phê duyệt, phạm vi và thời hạn; post một lần, đối soát AP–GL và khóa lại.
7. Xác nhận audit ghi đủ người yêu cầu, người duyệt, người thao tác, thời điểm và báo cáo bị ảnh hưởng.

**Pass** khi không có giao dịch âm thầm post vào kỳ đã khóa, không phát sinh trùng, quyết định nghiệp vụ có thẩm quyền và đối soát sau xử lý đạt. Chỉ nhận HTTP 200 hoặc trạng thái message “received” chưa đủ chứng minh giao dịch đã được ghi sổ đúng.

### 15.3. Bằng chứng nghiệm thu

- Calendar definition và mapping kỳ được phê duyệt.
- Ma trận posting period theo pháp nhân, ledger, phân hệ và role.
- Kết quả positive/negative test cho UI, API, batch và service account.
- Close checklist có owner, dependency, timestamp, trạng thái và evidence.
- Báo cáo đối soát subledger–GL, intercompany và số dư sau cutover.
- Reopen request, approval, audit log, report rerun và close confirmation.
- Tài liệu đào tạo, runbook xử lý giao dịch đến muộn và đầu mối support.

## 16. Chỉ số theo dõi chất lượng khóa sổ

| Chỉ số | Cách đo tham khảo | Ý nghĩa |
|---|---|---|
| Close cycle time | Ngày/giờ từ cut-off đến sign-off cuối cùng | Theo dõi tốc độ khóa sổ |
| On-time close rate | Số pháp nhân/kỳ đóng đúng lịch / tổng pháp nhân/kỳ đến hạn | Đo độ tin cậy kế hoạch |
| Reopen frequency | Số lần reopen theo pháp nhân/phân hệ/kỳ | Phát hiện lỗi cut-off hoặc kiểm soát |
| Late posting count/value | Số lượng và giá trị giao dịch đến sau cut-off | Đo chất lượng vận hành và nguồn dữ liệu |
| Subledger–GL difference | Chênh lệch số dư theo tài khoản/kỳ | Phát hiện interface và hạch toán sai |
| Unreconciled intercompany | Số cặp giao dịch nội bộ chưa khớp | Rủi ro hợp nhất |
| Close task overdue | Số tác vụ quá hạn theo owner | Tìm nút thắt trong close calendar |
| Interface error backlog | Số/thời gian thông điệp lỗi còn tồn | Đánh giá độ ổn định tích hợp |
| Manual journal after close | Số bút toán tay sau hard close/reopen | Theo dõi ngoại lệ và kiểm soát |

Chỉ số phải có phạm vi, kỳ đo và nguồn dữ liệu rõ. Giảm close cycle time không phải mục tiêu duy nhất; nếu tốc độ tăng nhưng reopen, late posting hoặc chênh lệch subledger–GL tăng, chất lượng close có thể đang xấu đi.

## 17. Tình huống thực hành: đóng kỳ nhiều pháp nhân

**Bối cảnh giả định:** Tập đoàn An Phú có VN01 và VN02 cùng dùng năm tài chính tháng 1–12; SG01 dùng năm tài chính 01/04–31/03. Tập đoàn cần báo cáo quản trị theo tháng dương lịch. ERP được cấu hình một môi trường chung nhưng posting period quản lý theo pháp nhân và phân hệ.

Tại ngày 31/12/2026:

- VN01 đã hoàn tất AP, AR và kho; GL chưa khóa vì còn một journal accrual chờ controller duyệt.
- VN02 đã khóa AP và GL; WMS gửi muộn một xác nhận xuất kho có event date 31/12 nhưng đến ERP ngày 02/01/2027.
- SG01 đang ở kỳ tháng 12 trong năm tài chính 01/04/2026–31/03/2027; AP đã khóa nhưng AR vẫn mở theo lịch địa phương.
- Giao dịch nội bộ giữa VN01 và VN02 có một cặp invoice/receipt lệch số lượng.
- Một nhân viên đề nghị mở lại P12 VN02 để post phiếu xuất kho; chưa có ticket, chưa phân tích ảnh hưởng và chưa có controller phê duyệt.

### Câu hỏi

1. Vì sao không thể chỉ dựa vào trạng thái “tháng 12 đã đóng” của tập đoàn để kết luận cả ba pháp nhân đã khóa?
2. Giao dịch WMS của VN02 cần được xử lý theo các bước nào trước khi quyết định kỳ post?
3. VN01 có thể hard close GL ngay khi journal accrual chưa duyệt không?
4. SG01 có thể đóng AR cùng ngày với AP chỉ để đồng bộ báo cáo tập đoàn không?
5. Giao dịch liên công ty lệch số lượng ảnh hưởng tới những đối soát nào?
6. Yêu cầu mở lại kỳ của nhân viên có đủ điều kiện không? Cần hồ sơ và người phê duyệt nào?

<details>
<summary>Gợi ý đáp án tự đối chiếu</summary>

1. Mỗi pháp nhân có lịch, trạng thái phân hệ và thẩm quyền riêng. SG01 dùng năm tài chính lệch, và AR vẫn mở; báo cáo tháng của tập đoàn là lớp mapping/hợp nhất, không tự thay thế trạng thái posting của pháp nhân.
2. Kiểm tra message ID, trạng thái post, event timestamp, timezone, chứng từ WMS, pháp nhân, kỳ P12 và việc đã có accrual/điều chỉnh hay chưa. Đối soát nguồn–đích, phân loại lỗi; controller VN02 quyết định kỳ hiện tại, điều chỉnh hoặc đề nghị reopen. Integration owner không tự đổi posting date.
3. Không nên sign-off/hard close GL khi journal cần thiết chưa được duyệt. Cần controller review và phê duyệt hoặc ghi rõ quyết định không ghi nhận trong kỳ theo chính sách trước khi khóa.
4. Không tự động. SG01 phải theo close calendar và chính sách riêng; báo cáo tập đoàn có thể có mốc tổng hợp khác, nhưng không ép đóng AR nếu chưa đủ điều kiện nghiệp vụ/kế toán.
5. Đối chiếu số lượng, giá trị, phải thu/phải trả liên công ty, tồn kho và báo cáo hợp nhất. Phải xác định bên nào giao/nhận sai và owner xử lý; không xác nhận khớp khi hai đầu lệch.
6. Chưa đủ. Cần ticket nêu chứng từ, nguyên nhân, giá trị, kỳ/phân hệ, ảnh hưởng báo cáo và lý do không xử lý kỳ hiện tại; controller/kế toán trưởng VN02 và cấp liên quan phê duyệt theo thẩm quyền. IT chỉ thao tác mở đúng phạm vi/thời hạn sau khi có duyệt; phải đối soát, ký và khóa lại.

</details>

## 18. Checklist thiết kế và bàn giao lịch tài chính

1. **Lịch theo pháp nhân/sổ đã được xác nhận:** năm tài chính, kỳ, kỳ đặc biệt, múi giờ và lịch ngày làm việc.
2. **Quy tắc ngày giao dịch rõ:** document date, event date, posting date, tax date và exchange-rate date.
3. **Ma trận posting period đầy đủ:** pháp nhân, ledger, phân hệ, loại giao dịch, role và trạng thái khóa.
4. **Cut-off và close calendar có owner:** mốc, phụ thuộc, đầu ra, người duyệt và escalation.
5. **Đối soát có bằng chứng:** subledger–GL, kho, ngân hàng, tài sản, payroll và intercompany.
6. **Giao dịch tự động được kiểm soát:** UI, API, batch, service account, retry, queue và replay.
7. **Reopen có workflow:** lý do, phạm vi, thời hạn, người duyệt, người thao tác, audit và khóa lại.
8. **Migration có mapping kỳ:** số dư, open items, giao dịch dở dang, lịch sử và cutover date.
9. **SIT/UAT có ca âm tính:** post sau khóa, gửi lặp, sai pháp nhân, sai kỳ, quyền trái phép và reopen.
10. **Vận hành sau go-live có runbook:** close task, ticket, SLA, log, báo cáo và người trực.
11. **NFR và báo cáo đã được thử:** thời gian chạy close, batch, backup/restore và báo cáo phiên bản.
12. **Biên bản nghiệm thu có chữ ký:** controller, chủ quy trình, IT, dữ liệu và cấp có thẩm quyền theo phạm vi.

Lịch tài chính và quy tắc khóa/mở kỳ chỉ đáng tin khi mỗi giao dịch được ghi đúng pháp nhân, sổ và kỳ; mọi phân hệ có thể đối soát; giao dịch đến muộn được xử lý có chủ sở hữu; và ngoại lệ mở lại kỳ có phê duyệt, giới hạn, audit cùng bước khóa lại. Khi các điều kiện này được thiết kế và kiểm thử trước cutover, doanh nghiệp có cơ sở duy trì báo cáo nhất quán qua nhiều kỳ và nhiều đơn vị.
