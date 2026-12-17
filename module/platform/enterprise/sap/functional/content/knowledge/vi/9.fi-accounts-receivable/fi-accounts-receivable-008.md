# Xử lý credit memo, khoản tranh chấp và chênh lệch thanh toán

## 1. Mục tiêu và phạm vi

Một khoản thu thấp hơn hóa đơn có thể xuất phát từ nhiều nguyên nhân: khách đang trả từng phần, hàng bị khiếu nại, hóa đơn sai giá, phí ngân hàng, chiết khấu, thuế khấu trừ hoặc chuyển tiền nhầm tham chiếu. Cùng một số chênh lệch có thể cần những cách xử lý kế toán khác nhau.

Bài học thuộc phạm vi SAP_FUNCTIONAL, tập trung vào FI-AR và quan hệ với SD, ngân hàng, SAP Dispute Management. Mục tiêu là chọn đúng cách giữ hoặc giảm công nợ, theo dõi được nguyên nhân và kiểm chứng kết quả giữa chứng từ, sổ chi tiết khách hàng và tài khoản tổng hợp.

Sau bài học, người học cần làm được các việc sau:

- Phân biệt credit memo đã ghi sổ với credit memo request, dispute case và ghi nhận tiền thu.
- Đọc được sự khác nhau giữa partial payment, residual item và khoản chênh lệch đã charge off.
- Lập bút toán, tính số dư và xác định những item còn mở sau từng cách xử lý.
- Hiểu vai trò riêng của reason code, tolerance group, phê duyệt và xác định tài khoản.
- Giải quyết tranh chấp bằng bằng chứng nghiệp vụ, không giảm công nợ chỉ từ trạng thái hồ sơ.
- Phát hiện trường hợp giảm công nợ hai lần bằng credit memo và write-off cho cùng một khoản.

Các tên ứng dụng và trường SAP có thể khác theo sản phẩm, phiên bản và phạm vi được kích hoạt. Bài xét customer subledger FI-AR; không chuyển nguyên cách xử lý của FI-CA, Convergent Invoicing hoặc giải pháp ngành sang FI-AR. Mã khách hàng, chứng từ và reason code trong ví dụ là giả định độc lập để thực hành.

Các ca số học mặc định dùng một company code, đồng tiền VND, không có số dư đầu kỳ và bỏ qua thuế, tỷ giá, phí, chiết khấu trừ khi được nêu rõ. Giả định này làm rõ công nợ, không thay thế quy tắc thuế hoặc chính sách kế toán thực tế.

## 2. Bốn câu hỏi trước khi chọn nghiệp vụ SAP

Trước khi xử lý khoản thiếu, người dùng cần trả lời bốn câu hỏi:

1. **Đã nhận bao nhiêu tiền thật?** Dựa trên sao kê hoặc chứng từ thu và trạng thái xử lý ngân hàng.
2. **Giá trị hóa đơn đã ghi sổ có đúng không?** Nếu sai giá trị bán hoặc có điều chỉnh được chấp nhận, cần chứng từ điều chỉnh phù hợp.
3. **Phần chưa trả còn là khoản phải thu hay đã được phép giảm/xóa?** Quyết định này cần cơ sở nghiệp vụ và thẩm quyền.
4. **Dòng nào phải tiếp tục mở và theo dõi ở đâu?** Cần chọn partial payment, residual item hoặc xử lý khác phù hợp.

Ví dụ hóa đơn 100 triệu, khách chuyển 90 triệu. Dữ kiện duy nhất chắc chắn từ số tiền là ngân hàng nhận 90 và chênh lệch so với hóa đơn là 10. Chưa đủ cơ sở để nói 10 là giảm giá được chấp nhận, phí doanh nghiệp chịu hay khoản khó đòi.

Nếu khách chỉ trả đợt đầu 90, doanh nghiệp còn phải thu 10. Nếu doanh nghiệp chấp nhận giảm giá 10 và lập credit memo hợp lệ, khoản phải thu có thể hết. Nếu chưa đồng ý khiếu nại, có thể mở dispute case trong khi 10 vẫn là phải thu. Hệ thống phải phản ánh quyết định thực tế, không chọn cách làm chỉ để màn hình clearing có chênh lệch bằng 0.

## 3. Phân biệt các đối tượng và tác động kế toán

| Đối tượng | Mục đích | Tự tạo tiền ngân hàng? | Tự giảm công nợ đã ghi sổ? |
|---|---|---|---|
| Credit memo request trong luồng SD được xét | Đề nghị điều chỉnh để xem xét và chuyển billing | Không | Chưa, khi mới là request |
| Credit memo đã post FI | Ghi nhận khoản giảm nghĩa vụ thanh toán của khách theo căn cứ hợp lệ | Không | Có, qua dòng Có customer |
| Dispute case | Quản lý khiếu nại, người xử lý, bằng chứng và kết quả | Không | Không chỉ bằng việc tạo/đổi trạng thái case |
| Partial payment | Ghi nhận tiền đã nhận, giữ invoice và payment là các item mở | Có khi ghi nhận tiền thu | Giảm số dư ròng bằng khoản đã nhận |
| Residual item | Clearing các item gốc và tạo item mới cho phần còn lại | Có khi gắn nghiệp vụ thu tiền | Không tự tha phần còn lại; phần đó vẫn được giữ trên customer |
| Charge-off/write-off | Chuyển khoản phải thu được phép xóa sang tài khoản xác định | Không phải tiền khách chuyển | Có, đối với phần được ghi giảm |
| Clearing không chênh lệch | Ghép những dòng Nợ/Có hợp lệ đã cân bằng | Không tự tạo tiền | Đóng các item được chọn; có thể không đổi số dư ròng |
| Hoàn tiền | Trả lại một khoản Có còn thuộc khách theo phê duyệt | Làm giảm ngân hàng khi thực trả | Giảm khoản Có phải xử lý trên customer |

Bảng này là khung phân tích nghiệp vụ. Một chức năng tích hợp có thể vừa tạo chứng từ kế toán vừa cập nhật case, nhưng phải đọc chứng từ do nó sinh ra để biết công nợ đã thay đổi ra sao.

### 3.1. Credit memo không phải tiền khách đã trả

Với một điều chỉnh giảm giá đã được chấp nhận, bút toán giản lược có thể là:

| Nợ | Có |
|---|---|
| Tài khoản giảm doanh thu/doanh thu điều chỉnh phù hợp | Customer, phản ánh ở tài khoản tổng hợp phải thu |

Nếu có thuế, sẽ có thêm logic thuế liên quan. Không mặc định mọi credit memo đều ghi vào cùng một tài khoản chi phí hay doanh thu. Nguồn nghiệp vụ, thiết kế xác định tài khoản và yêu cầu địa phương quyết định cách hạch toán.

Trong quy trình sửa hóa đơn thu quá mức được SAP mô tả, credit memo làm giảm receivable; xem [Processing Invoice Corrections with Credit and Debit Memos](https://learning.sap.com/courses/applying-business-processes-in-sap-s-4hana-sales-execution-and-order-management/processing-invoice-corrections-with-credit-and-debit-memos_3b9e1d4f-6a8c-4b2e-9f3d-7c5a4b8e2d6f).

Không ghi Nợ ngân hàng cho một credit memo chỉ vì nó làm giảm khoản khách phải trả. Ngân hàng chỉ tăng khi có khoản thu thực tế tương ứng.

### 3.2. Request và credit memo đã post là hai giai đoạn

Một credit memo request có thể còn bị billing block hoặc chờ phê duyệt. Người dùng phải kiểm tra credit memo billing đã được tạo chưa, FI đã post chưa và dòng customer đã xuất hiện chưa.

Trong solution process Invoice Correction with Credit Memo BKL, request được xem xét, giải phóng cho billing rồi mới tạo credit memo và journal entry. Cách tính chênh lệch và loại request khác với luồng credit memo tổng quát; xem [Using Solution Process: Invoice Correction with Credit Memo (BKL)](https://learning.sap.com/courses/implementing-sap-s-4hana-cloud-public-edition-sales-complaint-processing/using-solution-process-invoice-correction-with-credit-memo-bkl_ce81944e-c63d-4196-af4a-a9fb25471a30).

Do đó, email “đã tạo yêu cầu credit 8 triệu” chưa chứng minh phải thu đã giảm 8 triệu. Cần đi hết chuỗi request — billing — accounting document và đối chiếu giá trị thực đã post.

### 3.3. Dispute case và khoản phải thu không phải hai khoản để cộng

Case có thể tham chiếu invoice, khoản thiếu hoặc các đối tượng kế toán liên quan. Nó giúp phối hợp FI với bán hàng, giao nhận, chất lượng và người phê duyệt.

Nếu residual item còn phải thu 12 triệu và dispute case theo dõi cùng 12 triệu, tổng phải thu không phải 24 triệu. Case đang mô tả lý do và quá trình giải quyết của khoản phải thu, không tạo thêm một bản sao giá trị để cộng vào sổ cái.

SAP hỗ trợ cập nhật case từ những kết quả kế toán như incoming payment, credit memo clearing, transfer posting và write-off khi có process integration. Khi không có tích hợp này, bước kế toán không tự được cập nhật tương tự; xem [Process Integration with Accounts Receivable Accounting](https://help.sap.com/docs/SAP_S4HANA_ON-PREMISE/3cb1182b4a184bdd93f8d62e3f1f0741/d505d65378024308e10000000a174cb4.html).

Không dùng riêng trạng thái “accepted”, “resolved” hoặc “closed” để thay cho bằng chứng credit memo, thu tiền hay xóa nợ.

## 4. Partial payment, residual item và charge-off

### 4.1. Partial payment giữ các dòng gốc còn mở

Giả sử invoice 100, khách trả 90. Với partial payment, dòng invoice Nợ 100 và dòng payment Có 90 vẫn là các open item theo phương pháp này. Số dư ròng khách hàng là Nợ 10.

| Open item | Nợ | Có |
|---|---:|---:|
| Invoice gốc | 100 | 0 |
| Partial payment | 0 | 90 |
| Tổng ròng | 10 | 0 |

Không mô tả invoice gốc là đã bị sửa thành 10. Dòng invoice vẫn có giá trị 100; số còn phải thu được đọc từ quan hệ với khoản trả 90.

### 4.2. Residual item thay tập item mở bằng phần còn lại

Cũng với invoice 100 và nhận 90, phương pháp residual clearing các item gốc và tạo item mới Nợ 10 tham chiếu invoice gốc. Số dư khách hàng cũng là Nợ 10 nhưng hình thức dòng mở khác.

| Đối tượng sau xử lý | Giá trị | Trạng thái theo mô hình |
|---|---:|---|
| Invoice gốc 100 | 100 | Cleared |
| Phần thanh toán dùng trong clearing | 90 | Đã được xử lý trong chứng từ clearing |
| Residual item mới | 10 | Open |

SAP phân biệt rõ hai phương pháp ở tác động lên line item, dù customer balance có thể giống nhau; xem [Partial Payments Versus Residual Items](https://help.sap.com/docs/SAP_S4HANA_CLOUD/918bca53037f408f91a2295d04ac16bc/279bad94d6414e05aab0cacf42eb3803.html?locale=en-US).

Residual item không tự là credit memo, không tự làm giảm doanh thu và không chứng minh khách được miễn phần 10. Phải thu 10 vẫn tồn tại trên item mới.

### 4.3. Charge-off chuyển phần chênh lệch khỏi phải thu

Nếu được phép chấp nhận/xóa chênh lệch 10 thay vì giữ phải thu, kết quả kế toán có thể là:

| Nợ | Có | Số tiền |
|---|---|---:|
| Ngân hàng | Customer | 90 |
| Tài khoản xử lý chênh lệch phù hợp | Customer | 10 |

Customer được giảm đủ 100. Phần 10 không còn mở trên customer vì đã được chuyển sang tài khoản xử lý chênh lệch. Đây là quyết định khác hẳn residual item 10 tiếp tục phải thu.

Trong các ứng dụng được SAP mô tả, reason code có cờ **Charge Off** có thể đưa chênh lệch vào G/L riêng thay vì tạo residual item hoặc giữ theo ý định partial payment. Cần đọc cấu hình cờ này trước khi chọn code; xem [Reason Codes](https://help.sap.com/docs/SAP_S4HANA_CLOUD/918bca53037f408f91a2295d04ac16bc/1bbe9ae6af1a431aa8584f6edd919918.html).

Không chọn một code có tên “hàng hỏng” mà không kiểm tra tác động. Cùng mô tả nghiệp vụ nhưng thiết kế cờ và tài khoản có thể khác giữa hệ thống.

### 4.4. Chọn theo mục tiêu nghiệp vụ

| Tình huống | Mục tiêu | Phương án cần xem xét |
|---|---|---|
| Khách trả đợt đầu, còn phải trả tiếp | Giữ phải thu | Partial payment hoặc residual theo chính sách |
| Khách khấu trừ chưa được chấp nhận | Giữ phần còn phải thu và điều tra | Residual/partial kết hợp dispute |
| Hóa đơn sai giá, doanh nghiệp chấp nhận giảm | Điều chỉnh giá trị bán | Credit memo theo nguồn phù hợp, rồi clearing |
| Chênh lệch nhỏ đủ điều kiện được chấp nhận | Kết thúc khoản nhỏ theo chính sách | Tolerance và account determination phù hợp |
| Khoản nợ không thu được đã được duyệt xóa | Ghi nhận kết quả xử lý nợ | Write-off theo thẩm quyền và phân loại kế toán |
| Khách trả thừa | Giữ quyền lợi của khách để phân bổ/hoàn | Credit balance/on-account hoặc quy trình phù hợp |

Không phải mọi khoản thiếu đều là dispute. Một lịch trả góp được thỏa thuận rõ không nhất thiết là khiếu nại. Ngược lại, khoản đang tranh chấp có thể tồn tại trước khi khách chuyển tiền thiếu.

## 5. Reason code, tolerance và các lớp kiểm soát

### 5.1. Ba loại “lý do” cần phân biệt

| Loại lý do | Dùng ở đâu | Điều cần kiểm tra |
|---|---|---|
| Lý do credit memo/request | Quy trình bán hàng hoặc điều chỉnh hóa đơn | Cơ sở giảm giá, trả hàng, sai số lượng hoặc sai điều kiện |
| Reason code chênh lệch thanh toán | FI incoming payment/clearing | Residual hay charge-off, tài khoản, thông báo và phân tích |
| Dispute reason/root cause | Hồ sơ tranh chấp | Nguyên nhân khiếu nại và nguyên nhân gốc sau điều tra |

Các mã có thể được ánh xạ theo thiết kế, nhưng không mặc định chúng cùng một danh mục. Một reason code FI không tự chứng minh credit memo đã được phê duyệt. Một root cause trong case cũng không tự xác định tài khoản kế toán.

Dùng mã giả định RC_DMG trong bài để mô tả “khách khấu trừ do hàng hỏng”. Trước thực hành cần xác nhận RC_DMG có tồn tại không, có cờ Charge Off không và được phép dùng cho phương pháp nào. Không nhập mã giả định nếu hệ thống chưa định nghĩa.

### 5.2. Tolerance là giới hạn xử lý, không phải giấy chấp nhận mọi khiếu nại

Tolerance group liên quan đến quyền của người xử lý và điều kiện cho khách hàng có thể giới hạn số tuyệt đối, tỷ lệ hoặc các xử lý được phép. SAP kiểm tra các ngưỡng liên quan khi xử lý payment difference; xem [Managing Payment Differences](https://learning.sap.com/courses/customizing-core-settings-in-financial-accounting-in-sap-s4hana/managing-payment-differences).

Ví dụ giả định riêng cho đào tạo:

| Nhóm | Giới hạn số tiền | Giới hạn tỷ lệ trên cơ sở 100 triệu |
|---|---:|---:|
| Customer | 0,10 triệu | 0,05% = 0,05 triệu |
| Employee | 0,08 triệu | 0,10% = 0,10 triệu |

Nếu thiết kế yêu cầu thỏa mọi ngưỡng trên, mức nhỏ nhất trong ví dụ là 0,05 triệu. Chênh lệch 0,04 triệu có thể nằm trong các ngưỡng số học; chênh lệch 0,06 triệu vượt giới hạn tỷ lệ customer dù vẫn nhỏ hơn giới hạn số tiền 0,10 triệu.

Đây không phải ngưỡng khuyến nghị của SAP hoặc doanh nghiệp. Cơ sở tính phần trăm, đồng tiền, loại chênh lệch, quyền và điều kiện thực tế phải được kiểm tra bằng cấu hình và simulation. Còn phải xác định đây có đúng loại chênh lệch được phép tự xử lý không.

Không tăng tolerance từ vài chục nghìn lên hàng chục triệu chỉ để clearing một khoản tranh chấp lớn. Nếu cần thay đổi chính sách, phải có quyết định và kiểm chứng tác động trên tập giao dịch phù hợp.

### 5.3. Dữ liệu và cấu hình cần kiểm chứng

| Đối tượng | Nội dung cần xác nhận |
|---|---|
| Customer/company code | Tài khoản tổng hợp, tolerance group, dữ liệu thu tiền liên quan |
| Người dùng | Tolerance/authorization tương ứng; không giả định nhóm rỗng nghĩa là không giới hạn |
| Reason code FI | Tác động residual/charge-off, cờ, tài khoản và chức năng được hỗ trợ |
| Xác định tài khoản chênh lệch | Đúng company code, nghiệp vụ, tài khoản thu/chi hoặc điều chỉnh |
| Điều kiện residual | Baseline date, payment terms, dunning key/level nếu áp dụng |
| Credit memo | Nguồn chứng từ, tham chiếu invoice, thuế, tài khoản và trạng thái post |
| Dispute case | Case type, người xử lý, reason, trạng thái và process integration |
| Ngân hàng | Khoản thu gốc, trạng thái sao kê, tài khoản trung gian và dấu hiệu trùng |
| Báo cáo | Key date, company code, đồng tiền, nhóm item, trạng thái clearing |

Điều kiện thanh toán của residual có thể được điều khiển theo cấu hình, chẳng hạn lấy theo item đã clearing hoặc dùng điều kiện cố định. Không tự cấp lại hạn thanh toán dài hơn chỉ vì tạo item mới; xem [Managing Payment Differences](https://learning.sap.com/courses/customizing-core-settings-in-financial-accounting-in-sap-s4hana/managing-payment-differences).

## 6. Ca xuyên suốt: hóa đơn 120, nhận 108, chấp nhận giảm 8

### 6.1. Dữ kiện đầy đủ

Đây là tình huống học tập giả định. Công ty C200 bán thiết bị cho khách KH220. Hóa đơn INV-C01 là 120.000.000 VND. Khách chuyển 108.000.000 VND và thông báo giữ lại 12.000.000 VND do một số thiết bị bị hỏng khi giao nhận.

Doanh nghiệp chưa chấp nhận khoản khấu trừ ở ngày nhận tiền. Chính sách của ca chọn residual item để theo dõi phần thiếu và dùng dispute case để điều tra. Sau đó doanh nghiệp xác nhận 8.000.000 VND là điều chỉnh hợp lệ, lập credit memo CM-C01. Phần 4.000.000 VND còn lại bị bác và khách đồng ý trả tiếp.

| Thông tin | Giá trị/giả định |
|---|---|
| Company code | C200 |
| Customer | KH220 |
| Đồng tiền | VND |
| Số dư đầu kỳ | 0 |
| Invoice | INV-C01, 120 triệu |
| Tiền nhận lần đầu | PAY-C01, 108 triệu |
| Chênh lệch chưa chấp nhận | 12 triệu |
| Phương pháp theo dõi phần thiếu | Residual item RES-C01 |
| Dispute case | DSP-C01 |
| Giảm giá trị được chấp nhận | 8 triệu, qua CM-C01 |
| Khoản phải thu tiếp sau quyết định | 4 triệu |
| Tiền nhận cuối | PAY-C02, 4 triệu |
| Thuế, phí, tỷ giá và chiết khấu | Không xét trong ca |

Tài khoản ký hiệu: R_AR là tài khoản tổng hợp phải thu; B_IN là ngân hàng thực của ca; REV là doanh thu; REV_ADJ là tài khoản giảm doanh thu/điều chỉnh doanh thu được thiết kế cho credit memo này. R_AR phản ánh các dòng KH220; không cộng cả hai góc nhìn vào tổng phải thu.

### 6.2. Ngày 05/08/N: ghi nhận hóa đơn

| Nợ | Có | Số tiền, triệu VND |
|---|---|---:|
| KH220, tổng hợp tại R_AR | REV | 120 |

Sau post, invoice INV-C01 Nợ 120 đang mở. Chưa có tiền nhận, chưa có credit memo và chưa có khoản giảm phải thu nào.

Trong ca này hóa đơn ban đầu đã phản ánh giá trị bán theo hồ sơ tại thời điểm lập. Khiếu nại sau giao hàng sẽ được đánh giá bằng chứng từ điều chỉnh, không sửa nội dung một chứng từ đã post như thể nó chưa từng tồn tại.

### 6.3. Ngày 02/09/N: nhận 108 và tạo residual 12

Người dùng đối chiếu sao kê, chọn đúng INV-C01 và xác nhận số tiền thực nhận chỉ là 108. Khoản 12 chưa được doanh nghiệp chấp nhận giảm.

Bút toán tổng hợp cho mô hình residual của ca:

| Dòng | Nợ | Có | Số tiền |
|---|---|---|---:|
| 1 | B_IN | — | 108 |
| 2 | KH220 — residual RES-C01 | — | 12 |
| 3 | — | KH220 — dòng đối ứng dùng clearing invoice gốc | 120 |
| Tổng | 120 | 120 | |

Dòng Có customer 120 clearing invoice gốc Nợ 120; residual Nợ 12 tiếp tục mở và tham chiếu INV-C01. Các dòng customer trong chứng từ thanh toán tạo thay đổi ròng Có 108, đúng số tiền đã thu.

Bảng này trình bày logic cân đối của ca. Layout và cách gom dòng trên chứng từ thực tế có thể khác; phải đọc cả posting document lẫn clearing relationship, không tìm đúng một dòng tên giống ví dụ.

Sau xử lý:

| Chỉ tiêu | Kết quả |
|---|---:|
| Ngân hàng tăng lũy kế | 108 |
| Phải thu ròng trên KH220/R_AR | Nợ 12 |
| Doanh thu theo invoice | 120 |
| Invoice INV-C01 | Cleared theo phương pháp residual |
| Item còn phải thu | RES-C01 Nợ 12 |
| Chi phí/write-off phát sinh từ phần 12 | 0 |

Việc invoice gốc đã cleared không chứng minh toàn bộ 120 đã vào ngân hàng. Chỉ có 108 được thu; 12 đã được chuyển thành residual receivable mới.

### 6.4. Tạo và xử lý case DSP-C01 cho khoản 12

Case tham chiếu đúng KH220, C200, RES-C01 và nguồn INV-C01. Hồ sơ có số tiền 12 triệu, mô tả hàng hỏng, người xử lý và tài liệu cần thu thập.

Việc tạo case không thêm một bút toán làm giảm 12. Tại thời điểm này:

~~~text
Phải thu đã ghi sổ = 12 triệu
Giá trị đang được điều tra trong case = 12 triệu
Tổng phải thu không phải 12 + 12 = 24 triệu
~~~

Người xử lý thu thập biên bản giao nhận, danh sách hàng bị hỏng, xác nhận chất lượng và điều kiện trách nhiệm theo hợp đồng. Bán hàng đề nghị phương án, bộ phận có thẩm quyền quyết định phần được chấp nhận.

Cần phân biệt “khách yêu cầu giảm 12” với “doanh nghiệp chấp nhận giảm 12”. Trong ca, kết luận sau điều tra chỉ chấp nhận 8; 4 vẫn cần thu.

### 6.5. Ngày 10/09/N: quyết định chấp nhận 8, không chấp nhận 4

Quyết định ghi rõ:

| Phần khiếu nại | Kết quả nghiệp vụ | Xử lý tiếp |
|---|---|---|
| 8 triệu | Có căn cứ, được chấp nhận | Tạo credit memo phù hợp và post FI |
| 4 triệu | Không có căn cứ để giảm theo kết luận của ca | Giữ phải thu, thông báo và thu tiếp |

Nếu mới có phê duyệt hoặc credit memo request, công nợ chưa được coi là đã giảm. Người dùng phải theo dõi tới credit memo đã post.

Không tạo write-off 8 đồng thời với việc lập credit memo 8. Quyết định chấp nhận một phần khiếu nại sẽ được phản ánh bằng một cơ chế giảm phù hợp; không dùng hai cơ chế cho cùng phần tiền.

### 6.6. Ngày 12/09/N: post credit memo CM-C01 8 triệu

Theo nguồn nghiệp vụ được áp dụng, CM-C01 đã được tạo, chuyển FI thành công và tham chiếu invoice/case đúng.

| Nợ | Có | Số tiền |
|---|---|---:|
| REV_ADJ | KH220/R_AR | 8 |

Ngân hàng không thay đổi ở bước này. Doanh thu sau điều chỉnh của ca là 120 - 8 = 112.

**Quy ước open item của ca:** sau post CM-C01, residual Nợ 12 và credit memo Có 8 tạm thời cùng mở cho tới khi khách trả thêm 4 và clearing ở bước kế tiếp.

| Open item sau CM-C01 | Nợ | Có |
|---|---:|---:|
| RES-C01 | 12 | 0 |
| CM-C01 | 0 | 8 |
| Tổng ròng cần thu | 4 | 0 |

Không nói RES-C01 đã được tự sửa từ 12 xuống 4. Nếu triển khai chọn clearing trung gian và tạo residual mới 4 thì phải đọc chứng từ mới đó; ca đang dùng quy ước giữ hai dòng mở.

Trong case, người xử lý cập nhật kết luận và kiểm tra liên kết CM-C01. Tên các trường amount, trạng thái và cách tự cập nhật phụ thuộc process integration. Không gõ tay một trường số tiền thành 0 rồi coi như đã hoàn tất xử lý FI.

### 6.7. Ngày 18/09/N: thu thêm 4 và clearing

Khách chuyển thêm 4 theo kết luận đã thống nhất:

| Nợ | Có | Số tiền |
|---|---|---:|
| B_IN | KH220/R_AR | 4 |

Chọn đúng RES-C01 Nợ 12, CM-C01 Có 8 và PAY-C02 Có 4. Tổng lựa chọn cân bằng:

~~~text
12 - 8 - 4 = 0
~~~

Sau clearing, không còn phải thu của nhánh này. Xác minh số clearing document và ngày clearing trên từng item. Kiểm tra case đã nhận đủ kết quả kế toán và được đóng theo quy trình của hệ thống.

Nếu case chưa cập nhật dù FI đã đúng, phải xác định đó là lỗi liên kết/tích hợp hoặc bước xử lý hồ sơ còn thiếu; không lập lại credit memo hoặc receipt để làm trạng thái case đổi.

### 6.8. Bảng vận động toàn ca

Đơn vị: triệu VND.

| Sau sự kiện | Ngân hàng tăng lũy kế | Phải thu ròng Nợ | Doanh thu sau điều chỉnh | Giá trị giảm bằng CM lũy kế |
|---|---:|---:|---:|---:|
| Invoice 120 | 0 | 120 | 120 | 0 |
| Thu 108, residual 12 | 108 | 12 | 120 | 0 |
| Tạo/điều tra case | 108 | 12 | 120 | 0 |
| Quyết định giảm 8 nhưng chưa post CM | 108 | 12 | 120 | 0 |
| CM 8 đã post | 108 | 4 | 112 | 8 |
| Thu thêm 4 và clearing | 112 | 0 | 112 | 8 |

Các đẳng thức cần giải thích được:

~~~text
Giá trị hóa đơn gốc = Tiền đã thu + Credit memo + Phải thu còn lại
Sau CM, trước thu cuối: 120 = 108 + 8 + 4
Cuối ca:                120 = 112 + 8 + 0
~~~

Không đưa “giá trị case 12” vào vế giảm công nợ. Case là nguồn theo dõi quá trình; credit memo 8 và receipt 4 mới là các chứng từ giải quyết phần 12 theo dữ kiện.

### 6.9. Nếu chọn partial payment cho cùng đầu vào

Đây là nhánh thay thế để so sánh, không ghi thêm vào ca residual đã làm.

Sau khi nhận 108 dưới dạng partial payment:

| Item mở | Giá trị có dấu |
|---|---:|
| INV-C01 | +120 |
| PAY-C01 | -108 |
| Tổng phải thu | +12 |

Sau credit memo 8, tập mở có thêm CM-C01 -8; số phải thu ròng còn +4. Sau receipt cuối -4, có thể clearing các dòng của nhánh theo quy trình:

~~~text
120 - 108 - 8 - 4 = 0
~~~

Số dư và tiền cuối cùng giống nhánh residual, nhưng lịch sử item khác. Nhánh partial không có RES-C01 12. Không vừa giữ invoice và payment như partial, vừa tự tạo thêm residual 12 mà không clearing các dòng gốc; như vậy có thể ghi dư phần còn phải thu.

## 7. Thực hiện credit memo đúng nguồn

### 7.1. Xác định lý do kinh tế

Trước khi tạo credit memo, phải xác định nó giải quyết việc gì:

- Sai giá hoặc số lượng đã lập hóa đơn.
- Giảm giá được chấp nhận sau bán hàng.
- Hàng trả lại hoặc bồi hoàn theo quy trình liên quan.
- Một điều chỉnh khác có hồ sơ và tài khoản được phê duyệt.

Khách tự trừ tiền không đồng nghĩa doanh nghiệp đã chấp nhận giảm giá trị bán. Nếu còn phải điều tra, giữ khoản phải thu và quản lý tranh chấp thay vì lập credit memo ngay để khớp tiền nhận.

Một khoản nợ không thu được do mất khả năng thanh toán cũng không tự là điều chỉnh giá bán. Cần phân biệt nghiệp vụ write-off với credit memo để không sai doanh thu, báo cáo nguyên nhân và xử lý thuế.

### 7.2. Luồng SD

Với invoice do SD tạo, cần xác định quy trình credit memo, invoice correction, returns hoặc cancellation được doanh nghiệp áp dụng. Đi từ billing document nguồn để giữ quan hệ với hàng hóa, giá, thuế và báo cáo bán hàng.

Sơ đồ logic cho một luồng credit memo có request:

~~~text
Khiếu nại và bằng chứng
         |
         v
Quyết định chấp nhận điều chỉnh
         |
         v
Credit memo request ---> Review / release theo cấu hình
         |
         v
Credit memo billing document
         |
         v
Accounting document đã post
         |
         v
Customer credit item ---> Clearing với receivable liên quan
~~~

Một request đang chờ review hoặc billing bị lỗi chưa tạo kết quả FI hoàn chỉnh. Khi số request, số billing và số accounting document khác nhau, phải ghi nhận đủ quan hệ; không tìm chứng từ FI chỉ bằng số request rồi kết luận bị mất.

Các luồng BKL và Credit Memo Processing có thể dùng loại sales document và cấu trúc điều chỉnh khác nhau. Chỉ chọn luồng phù hợp thiết kế; không giả định mọi credit memo request đều có cấu trúc hai dòng chỉnh sửa giống nhau; xem [Using Solution Process: Invoice Correction with Credit Memo (BKL)](https://learning.sap.com/courses/implementing-sap-s-4hana-cloud-public-edition-sales-complaint-processing/using-solution-process-invoice-correction-with-credit-memo-bkl_ce81944e-c63d-4196-af4a-a9fb25471a30).

### 7.3. Luồng FI trực tiếp

Với nghiệp vụ được phép ghi trực tiếp ở FI, kiểm tra customer, company code, đồng tiền, tham chiếu invoice, tài khoản đối ứng, thuế và ngày hạch toán trước post. Không mặc định được dùng FI trực tiếp cho mọi điều chỉnh của SD.

Bằng chứng post thành công phải có:

| Thành phần | Điều cần chứng minh |
|---|---|
| Customer credit | Có đúng khách và company code |
| Tài khoản tổng hợp | Theo đúng customer và thiết kế, không đi lạc tài khoản |
| Tài khoản đối ứng | Phù hợp bản chất điều chỉnh |
| Thuế | Đúng thiết kế áp dụng cho chứng từ đó |
| Tham chiếu | Theo được invoice và căn cứ giảm |
| Giá trị | Không vượt hoặc lặp phần đã được điều chỉnh trước |
| Trạng thái | Đã post; parked/draft chưa được xem là số dư đã ghi |

Không nhập một bút toán trực tiếp vào tài khoản tổng hợp để giảm phải thu trên G/L trong khi customer item không đổi. Cần sử dụng nghiệp vụ customer phù hợp để giữ sổ chi tiết và tổng hợp nhất quán.

### 7.4. Invoice reference, hạn thanh toán và dunning

Credit memo Có cùng customer không bảo đảm sẽ được cấn đúng invoice nếu tham chiếu thiếu hoặc lựa chọn clearing sai. Cần giữ thông tin invoice gốc và giải thích việc credit được áp dụng cho item nào.

Credit memo có tham chiếu invoice và credit memo không gắn invoice có thể được chương trình dunning xử lý khác nhau về hạn và cấp nhắc nợ. SAP mô tả sự khác biệt này trong [Dunning Credit Memos](https://help.sap.com/docs/SAP_ERP/72b431fb78a649da9c8b46951e64fb88/1decd353ca9f4408e10000000a174cb4.html).

Vì vậy, chỉ nhập payment terms mà không kiểm tra invoice reference và baseline date có thể chưa cho kết quả mong muốn. Cần xem trước đề xuất dunning/thu tiền của phiên bản thực tế; không sửa một trường tham chiếu kỹ thuật theo mẹo chưa được xác nhận.

Nếu original invoice đã cleared, credit memo phát sinh sau đó có thể để lại khoản Có cho khách. Nó vẫn phải được phân bổ, cấn hóa đơn khác hoặc hoàn theo quyết định; không có nghĩa hóa đơn cũ đã tự được mở lại.

## 8. Quản lý khoản tranh chấp theo vòng đời

### 8.1. Tạo case bằng dữ liệu đủ để điều tra

Một case có thể bắt đầu trước thanh toán, lúc phát hiện short payment hoặc sau đó từ line item. Người học cần mô tả rõ:

| Nội dung | Ví dụ trong ca chính |
|---|---|
| Đối tượng | KH220, company code C200 |
| Chứng từ liên quan | INV-C01, PAY-C01, RES-C01 |
| Khoản khách phản đối | 12 triệu |
| Lý do khách nêu | Hàng hỏng khi giao nhận |
| Tài liệu còn thiếu | Biên bản, ảnh, xác nhận trách nhiệm, bảng giá liên quan |
| Người xử lý và phối hợp | FI-AR, chất lượng, giao nhận, bán hàng |
| Bước tiếp và thời hạn | Thu thập xác nhận, trình quyết định, phản hồi khách |
| Kết quả | Chấp nhận 8, thu tiếp 4, gắn chứng từ thực tế |

Nếu khách nêu nhiều lý do cho một invoice, có thể cần phân tách giá trị và trách nhiệm xử lý. Không tạo nhiều case cùng bao trọn 12 mà báo cáo lại cộng chúng thành 24 hoặc 36. Nếu thiết kế cho phép nhiều quan hệ, báo cáo phải giải thích giá trị trùng tham chiếu.

### 8.2. Ba số phải được đọc riêng

- **Số dư receivable đã ghi sổ:** lấy từ các customer item có hiệu lực.
- **Giá trị khách đang phản đối:** lấy từ hồ sơ và phạm vi khiếu nại.
- **Giá trị điều chỉnh/thu tiền đã hoàn thành:** lấy từ chứng từ FI liên quan.

Ở đầu ca, ba số lần lượt là 12, 12 và 0 sau lần thu đầu. Sau credit memo 8, receivable ròng còn 4, giá trị credit memo đã post là 8. Trường số tiền cụ thể trong case có thể thể hiện original amount, disputed amount hoặc thành phần giải quyết theo thiết kế; không đổi tên trường trong đầu rồi coi mọi số trong case là “AR còn lại”.

Kết luận từ bộ phận nghiệp vụ có thể đã hoàn tất trước khi credit memo post; hoặc FI đã post nhưng case chưa nhận cập nhật. Cần giữ cả trạng thái quyết định và trạng thái thực thi.

### 8.3. Tranh chấp không tự chặn mọi quy trình thu nợ

Tạo case không đủ để khẳng định invoice đã bị dunning block, payment block, loại khỏi collections hoặc loại khỏi credit exposure. Các ảnh hưởng này phụ thuộc thuộc tính, thiết lập và tích hợp cụ thể.

Nếu tổ chức cho tạm dừng nhắc nợ phần đang điều tra, phải xác định cơ chế được áp dụng, ai có quyền và khi nào gỡ. Không chặn toàn bộ customer nếu chỉ cần xử lý một phần của một invoice mà chưa xem tác động tới các khoản khác.

Việc có case cũng không tự đồng nghĩa phải lập dự phòng hoặc xóa nợ ngay. Đánh giá khả năng thu hồi là một quyết định kế toán khác, có thể cần hồ sơ và bút toán riêng.

### 8.4. Tạo case tự động phải có điều kiện

SAP cung cấp job tạo dispute case từ residual item của incoming payment tự động hoặc từ open receivable được chọn. Điều kiện có thể lọc theo dữ liệu sao kê, amount hoặc reason code; không phải mọi residual item đều tự thành case chỉ vì đã được post; xem [Automatic Creation of Dispute Cases](https://help.sap.com/docs/SAP_S4HANA_CLOUD/918bca53037f408f91a2295d04ac16bc/99191c54f807f47de10000000a174cb4.html).

Nếu case mong đợi không xuất hiện, kiểm tra:

1. Accounting document đã post và item đủ điều kiện chưa.
2. Company code, reason code, amount và thời gian có nằm trong lựa chọn không.
3. Job đã chạy chưa; log có loại item hoặc báo lỗi gì.
4. Case đã tồn tại nhưng đang được tìm ở bộ lọc khác không.

Không tạo lại receipt để kích hoạt case. Đó là cách có thể ghi trùng tiền mà vẫn không sửa đúng nguyên nhân lọc.

### 8.5. Đóng case dựa trên kết quả và quy trình

Trong một số luồng tích hợp, clearing credit memo hoặc khoản thu có thể cập nhật và đóng case tự động theo điều kiện. Luồng khác cần thao tác hoặc xác nhận bổ sung. SAP có mô tả một kịch bản chấp nhận khiếu nại, phát hành credit memo và tự đóng khi clearing trong [Execute Correction Activities](https://help.sap.com/docs/s4hana-cloud-best-practices/collections-and-dispute-management-bfc-cn/execute-correction-activities?locale=en-US&state=PRODUCTION&version=2608); không áp dụng máy móc kỳ vọng đó cho mọi case type.

Khi đóng DSP-C01 của ca chính, cần có kết luận chấp nhận 8, chứng từ CM 8, khoản thu 4, clearing và không còn receivable của nhánh. Nếu quyết định đóng case sau khi bác khiếu nại nhưng khoản nợ vẫn cần thu, hồ sơ phải thể hiện rõ việc tiếp tục thu; “case closed” không được báo cáo thành “customer đã trả hết”.

## 9. Các nhánh xử lý khác

Các nhánh sau độc lập với ca chính. Không cộng số liệu giữa các nhánh.

### 9.1. Chấp nhận toàn bộ hoặc bác toàn bộ

Với invoice 120 và tiền nhận 108, nếu chấp nhận toàn bộ phần thiếu 12 bằng credit memo hợp lệ:

~~~text
AR còn = 120 - 108 - 12 = 0
Tiền đã nhận = 108
Doanh thu sau điều chỉnh trong mô hình = 108
~~~

Nếu bác toàn bộ khiếu nại, chưa có cơ sở giảm giá trị bán. AR vẫn còn 12 và doanh thu vẫn 120. Khi khách trả thêm 12, ngân hàng nhận tổng 120 và AR về 0. Không tạo credit memo trong nhánh này chỉ để đóng case.

Nếu case được đóng sau kết luận bác khiếu nại nhưng khách chưa trả tiếp, báo cáo phải thể hiện việc tiếp tục thu khoản 12. Hoàn tất điều tra và hoàn tất thu nợ là hai thời điểm có thể khác nhau.

### 9.2. Khoản nợ không thu được sau khi đã bác khiếu nại

Một residual item 4 vẫn là phải thu sau quyết định bác. Nếu về sau có đánh giá không thu được và phê duyệt write-off, cần xử lý theo phân loại kế toán và tài khoản phù hợp, không tự dùng credit memo giảm giá bán.

Ví dụ giản lược: Nợ tài khoản chi phí xóa nợ đã duyệt 4/Có customer 4. AR giảm nhưng doanh thu không tự giảm thêm 4. Nếu đã có dự phòng hoặc yêu cầu kế toán khác, mô hình bút toán phải phản ánh thiết kế thực tế.

SAP có chức năng tự động write-off dispute case trong những điều kiện cấu hình, bao gồm trường hợp không cấp credit memo và khoản tranh chấp được đánh giá không thu được; xem [Schedule Dispute Management Jobs](https://help.sap.com/docs/SAP_S4HANA_ON-PREMISE/3cb1182b4a184bdd93f8d62e3f1f0741/f4d73d3d8b0c4320b34f55fa3f35a18a.html).

Trước dùng tự động hóa, cần xác định lựa chọn, ngưỡng, quyền, tài khoản và bằng chứng kết quả. Không coi mọi case quá hạn là khoản được phép xóa.

### 9.3. Credit memo phát sinh sau khi invoice đã thanh toán đủ

Invoice 100 đã được trả đủ 100 và clearing. Sau đó doanh nghiệp chấp nhận điều chỉnh 6, post CM 6:

| Thời điểm | Tiền nhận lũy kế | Số dư customer |
|---|---:|---:|
| Sau thanh toán đủ | 100 | 0 |
| Sau credit memo 6 | 100 | Có 6 |

Khoản Có 6 cần được cấn invoice khác hoặc hoàn theo quyết định. Nó không tự làm ngân hàng giảm 6 khi mới post CM.

Nếu hoàn thực tế 6 đúng quy trình, logic giản lược là Nợ customer 6/Có ngân hàng 6. Sau xử lý, customer về 0 và tiền nhận ròng còn 94. Phải kiểm tra chứng từ hoàn và trạng thái ngân hàng, không chỉ đề nghị thanh toán.

### 9.4. Khách trả thừa

Invoice 100 nhưng thực nhận 105, chưa có khoản phải thu khác được phép phân bổ:

~~~text
Customer balance = 100 - 105 = -5
~~~

Dấu âm biểu diễn số Có 5 cần xử lý cho khách. Tùy thiết kế, có thể giữ on-account, cấn invoice khác hoặc hoàn theo phê duyệt. Không tự ghi doanh thu khác cho phần thừa và không đổi sao kê thành 100 để che chênh lệch.

### 9.5. Thuế, phí, chiết khấu và ngoại tệ

Tiền nhận nhỏ hơn invoice chưa đủ để kết luận có khiếu nại cần credit memo:

| Khả năng | Nội dung xác minh |
|---|---|
| Chiết khấu thanh toán | Điều kiện, thời hạn và cơ sở tính đã thỏa chưa |
| Khách tự lấy chiết khấu | Doanh nghiệp có chấp nhận không; phần nào còn phải thu |
| Phí ngân hàng | Ai chịu phí, tiền chuyển gốc và số ghi nhận ròng |
| Khấu trừ thuế | Cơ sở, chứng từ và cơ chế kế toán được áp dụng |
| Tỷ giá | So cùng document currency và currency type |
| Sai tham chiếu | Khoản tiền thực sự thuộc invoice nào |
| Một khoản thu cho nhiều invoice | Payment advice và cách phân bổ được xác nhận |

Không chọn reason code “hàng hỏng” cho khoản thiếu do phí chỉ vì số tiền bằng nhau. Bản chất, tài khoản và hồ sơ khác nhau.

Ví dụ tính thuế độc lập: giả sử invoice có giá trị thuần 100, thuế giả định 10, tổng 110. Credit memo hợp lệ theo quy tắc của ca có giá trị thuần 8, thuế điều chỉnh 0,8, tổng 8,8. Khách đã trả 90:

~~~text
AR còn = 110 - 8,8 - 90 = 11,2
~~~

Không trừ chỉ 8 nếu dữ kiện yêu cầu giảm tổng 8,8. Thuế suất và cách điều chỉnh ở ví dụ chỉ là giả định số học, không phải hướng dẫn xác định thuế thực tế cho Việt Nam hoặc quốc gia khác.

Với ngoại tệ, tách phần khách chưa trả theo đồng tiền chứng từ khỏi chênh lệch theo đồng tiền công ty. Không sửa số tiền ngoại tệ thực nhận để ép số nội tệ khớp. Những khoản thuế, phí hoặc tỷ giá cần được chứng minh riêng trong cầu nối kế toán.

## 10. Quy trình thao tác và đối chiếu

### 10.1. Trước khi post

Chuẩn bị company code, customer/payer, đồng tiền, ngày hạch toán, số tiền thực nhận và tham chiếu ngân hàng. Đối chiếu payment advice với invoice, CM và các khoản thu đã có.

Cần nhìn đồng thời ba số: tiền nhận, tổng item được chọn và phần chênh lệch. Chọn nhầm một invoice cùng số tiền vẫn có thể làm màn hình cân bằng nhưng phân bổ sai.

Kiểm tra khoản tiền chưa được ghi bằng đường khác như electronic bank statement, lockbox hoặc thao tác thủ công. Một khoản thu thực chỉ được ghi đúng một lần; bước phân bổ lại không được làm ngân hàng tăng thêm.

### 10.2. Mô tả kết quả muốn đạt trước khi chọn reason code

Một mô tả đủ rõ có dạng:

- “Giữ invoice 120 và payment 108 mở, số ròng phải thu 12.”
- “Clearing invoice 120, tạo residual 12 tiếp tục phải thu.”
- “Post CM 8 hợp lệ để giảm khoản 12, phần 4 tiếp tục thu.”
- “Xử lý chênh lệch nhỏ theo chính sách đã duyệt vào tài khoản xác định.”

Nếu không nói được khoản thiếu sẽ nằm ở customer, G/L hay chứng từ điều chỉnh nào sau post, chưa đủ cơ sở chọn cách xử lý.

### 10.3. Đọc simulation và chứng từ đã post

| Đối tượng | Câu hỏi cần trả lời |
|---|---|
| Ngân hàng/tài khoản trung gian | Đúng tiền thật và chiều Nợ/Có chưa? |
| Customer | Đúng khách, company code và tổng giá trị có dấu chưa? |
| Phần thiếu | Residual hay G/L; có đúng ý định không? |
| Đối ứng | Tài khoản có phù hợp nguyên nhân không? |
| Reference | Theo được invoice, payment và căn cứ giảm chưa? |
| Thuế/tỷ giá | Dòng ngoài mô hình thuần có được giải thích không? |
| Clearing | Dòng nào đóng, dòng nào mở và ngày nào? |
| Case | Có đúng quan hệ, người xử lý và kết quả không? |

Simulation là bằng chứng trước post. Sau post vẫn phải kiểm tra accounting document và quan hệ clearing. Thông báo lưu thành công của request không thay cho chứng từ FI.

### 10.4. Cầu nối số dư

Với bộ giao dịch thuần không có thuế/tỷ giá:

~~~text
AR cuối
= AR đầu
+ Invoice và điều chỉnh tăng
- Credit memo hợp lệ
- Tiền thu áp dụng
- Write-off/charge-off hợp lệ
± Điều chỉnh khác có giải thích
~~~

Mỗi khoản chỉ nằm trong một nhóm. Nếu đã xuất phát từ tổng customer credit gồm cả tiền, CM và charge-off, không trừ ba nhóm thêm lần nữa.

Tạo case không có một dòng giảm riêng trong công thức. Tạo residual cũng không tự là khoản miễn nợ: nó thay tập dòng mở và giữ phần còn phải thu.

### 10.5. Key date, trạng thái hiện tại và aging

Ở ca chính:

| Key date | Tình trạng | AR Nợ |
|---|---|---:|
| 05/09/N | Đã thu 108, chưa CM | 12 |
| 15/09/N | CM 8 đã post, chưa thu cuối | 4 |
| Sau 18/09/N | Đã thu 4 và clearing | 0 |

Báo cáo open tại 15/09/N phải phản ánh residual +12 và CM -8 theo quy ước của ca, dù hiện tại hai dòng đã cleared vào 18/09/N. Bộ lọc “chỉ mở hiện tại” có thể bỏ mất trạng thái lịch sử cần đối chiếu.

Để so customer với tài khoản tổng hợp R_AR, cần cùng company code, key date, currency type, tài khoản và phạm vi ledger nếu có. Sổ chi tiết và tài khoản tổng hợp phản ánh cùng giá trị; không cộng chúng thành hai khoản phải thu.

Aging còn phụ thuộc baseline date, payment terms và cách trình bày credit. Residual bị gán hạn mới ngoài ý định có thể làm nợ trông mới hơn dù nguyên nhân nợ không đổi. Cần kiểm tra dữ liệu hạn, không chỉ tổng số dư.

## 11. Chẩn đoán và sửa sai lệch

### 11.1. Bảng khoanh vùng

| Hiện tượng | Bằng chứng xem trước | Hướng kiểm tra |
|---|---|---|
| Đã duyệt giảm nhưng AR chưa giảm | Request, billing và accounting document | Chưa tạo CM, chưa chuyển FI hoặc vẫn parked |
| Có CM nhưng invoice còn mở | Open items và clearing document | Chưa clearing hoặc chọn sai quan hệ |
| Invoice cleared nhưng vẫn còn nợ | Residual và reference | Không nhầm cleared invoice với đã thu đủ |
| Muốn residual nhưng không thấy khoản nợ mới | Reason code, Charge Off và G/L lines | Phần thiếu có thể đã đi G/L ngoài ý định |
| Case closed nhưng AR còn | Kết luận case và customer item | Bác khiếu nại nhưng vẫn cần thu, hoặc thiếu thực thi |
| FI đúng nhưng case chưa cập nhật | Quan hệ đối tượng, tích hợp và log | Không post lại receipt/CM để sửa liên kết |
| Customer có số Có bất thường | Receipt, CM và write-off cùng phạm vi | Tìm giảm trùng hoặc trả thừa thật |
| Ngân hàng tăng gấp đôi | Sao kê và receipt từ các nguồn | Kiểm tra ghi trùng một tiền nhận |
| Cùng lý do nhưng khác tài khoản | Mã, company code, account determination | Tên mô tả giống không bảo đảm tác động giống |
| Aging thay đổi mạnh sau residual | Baseline và payment terms | Kiểm tra cấp lại hạn ngoài ý định |
| Customer không khớp G/L | Ngày, currency, scope và các điều chỉnh | Chuẩn hóa phạm vi trước khi nghi lỗi reconciliation |

### 11.2. Vừa charge off vừa credit memo cho cùng phần thiếu

Invoice 100, nhận 96, phần 4 đang chờ xác minh. Người dùng nhầm reason code và charge off 4, đưa AR về 0. Sau đó người khác post CM 4 cho cùng khiếu nại:

~~~text
AR sau nhận và charge-off = 100 - 96 - 4 = 0
AR sau CM thêm 4 = 0 - 4 = -4
~~~

Số Có 4 không chứng minh khách chuyển thừa: tiền thật chỉ là 96. Nó có thể xuất hiện vì cùng phần 4 đã bị giảm hai lần.

Cần xác định quyết định đúng, nguồn CM, tài khoản charge-off và clearing liên quan. Sửa chứng từ không phù hợp theo chức năng được hỗ trợ, quyền và kỳ hạch toán. Không tạo debit memo không có căn cứ chỉ để lấy tổng về 0; cách đó che nguyên nhân.

### 11.3. Không thay tiền thật bằng số cần clearing

Đổi số thu 108 thành 120 để clearing invoice 120 sẽ làm sai ngân hàng. Tạo “phiếu thu” 8 cho credit memo cũng làm sai bản chất: CM giảm phải thu nhưng không tạo tiền.

Nếu chênh lệch do phí hoặc ngoại tệ chưa được hiểu, giữ nguyên bằng chứng gốc để phân tích. Không bỏ dấu, đổi tỷ giá hoặc sửa số tiền một cách tùy tiện để màn hình cân bằng.

### 11.4. Sửa chứng từ đã clearing

Trước khi sửa/đảo, xác định:

1. Chứng từ đến từ FI, SD billing hay giao diện ngân hàng.
2. Clearing nào đang nối invoice, residual, payment và CM.
3. Có cần reset clearing theo quy trình được hỗ trợ không.
4. Ngày đảo, kỳ và quyền có phù hợp quyết định kế toán không.
5. Case và hệ thống nguồn cần cập nhật lại quan hệ nào.

Reset clearing không có nghĩa tiền tự quay lại ngân hàng. Quan hệ item, đảo chứng từ và giao dịch tiền thật là những việc cần đánh giá riêng.

Hồ sơ sau sửa phải theo được bản gốc, bản đảo/điều chỉnh, khoản tiền thực và item còn hiệu lực. Không xóa lịch sử hoặc ghi trực tiếp vào tài khoản tổng hợp để ép số dư.

## 12. Phối hợp và kiểm chứng nghiệp vụ

| Vai trò | Kết quả cần cung cấp |
|---|---|
| FI-AR | Tiền, item, reason code, clearing và số còn phải thu |
| Bán hàng/SD | Nguồn invoice, giá bán, đề nghị credit và luồng billing |
| Chất lượng/giao nhận | Bằng chứng hàng thiếu, hỏng hoặc trách nhiệm liên quan |
| Người duyệt | Phần chấp nhận, phần tiếp tục thu hoặc khoản được xóa |
| Ngân hàng/treasury | Tiền nhận/hoàn thật và trạng thái sao kê |
| Cấu hình/FI-GL | Tolerance, đối ứng, reconciliation và tích hợp |
| Người xử lý dispute | Tài liệu, bước tiếp, kết luận và quan hệ chứng từ |

Người có quyền clearing không tự động được chấp nhận giảm giá lớn. Người duyệt cũng không nên thông báo “AR đã giảm” khi mới duyệt request và chưa có CM post.

Các ca kiểm chứng có giá trị gồm:

| Ca | Kết quả cần chứng minh |
|---|---|
| Partial 100/90 | Hai dòng mở +100 và -90, số ròng +10 |
| Residual 100/90 | Dòng gốc clearing, residual +10 và reference đúng |
| Code không Charge Off | Phần chưa chấp nhận không bị xóa sang G/L |
| Code có Charge Off | Đúng tiền, tài khoản và quyền theo chính sách |
| Request còn block | Chưa coi là credit đã ghi sổ |
| CM post, chưa clearing | Phân biệt số dư ròng với trạng thái từng dòng |
| Chấp nhận một phần | Chỉ giảm phần được duyệt, phần còn lại tiếp tục thu |
| Case đóng sau bác | Khoản nợ vẫn được quản lý đúng |
| CM sau invoice trả đủ | Số Có được quản lý, không tự coi đã hoàn |
| Báo cáo trước ngày clearing | Phản ánh đúng trạng thái lịch sử |

Giữ dữ kiện, chứng từ thực và quan hệ clearing/case để người khác có thể đối chiếu. Một ảnh “Post successful” chưa đủ chứng minh tài khoản và phân bổ đúng.

## 13. Bài tập tự thực hành

Mỗi bài độc lập. Đơn vị triệu VND, không có thuế, tỷ giá, phí, chiết khấu hoặc số dư đầu kỳ trừ khi nêu khác. Tự lập bút toán và bảng item mở trước khi xem phần đối chiếu.

### Bài 1 — Phân loại tác động

Đánh giá đúng/sai và nêu bằng chứng cần xem:

1. Request credit 9 chờ review đã làm AR giảm 9.
2. Invoice 100 và partial payment 90 còn mở có số dư Nợ 10.
3. Residual 10 nghĩa là doanh nghiệp đã miễn cho khách 10.
4. Case 10 tham chiếu residual 10 làm tổng phải thu tăng thành 20.
5. Reason code tên “khiếu nại” luôn giữ khoản phải thu.
6. Case closed luôn đồng nghĩa customer balance bằng 0.

### Bài 2 — Tranh chấp được chấp nhận một phần

C300/KH330 có invoice 200. Khách trả 184, khấu trừ 16 vì cho rằng sai giá. Doanh nghiệp chưa chấp nhận, chọn residual 16 và case theo dõi phần 16.

Sau điều tra, CM 11 được duyệt và post. Phần 5 còn lại khách đồng ý trả, sau đó thực trả 5 và clearing.

Yêu cầu:

- Lập logic bút toán nhận tiền/residual.
- Tính ngân hàng, AR và doanh thu sau thu đầu, sau CM, sau thu cuối.
- Liệt kê item mở sau CM nếu residual 16 và CM 11 cùng tạm mở.
- Giải thích vì sao không write-off thêm 11.
- Nêu bằng chứng hoàn tất thu nợ và xử lý hồ sơ.

### Bài 3 — Partial và residual

Invoice 80, thực nhận 65, chưa có giảm giá hay xóa nợ được chấp nhận.

Lập hai bảng độc lập: nhánh partial còn item nào; nhánh residual đóng item nào và tạo item gì; số dư mỗi nhánh bao nhiêu?

Nếu giữ nguyên partial +80 và -65 rồi tự tạo thêm residual Nợ 15 mà không clearing dòng cũ, tổng AR có thể thành bao nhiêu? Chỉ ra điểm sai.

### Bài 4 — Chọn reason code

Invoice 60, nhận 54, khách khấu trừ 6. Doanh nghiệp cần điều tra và muốn giữ khoản phải thu.

| Mã giả định | Tác động đã được xác nhận |
|---|---|
| RC_KEEP | Không Charge Off, dùng cho residual |
| RC_OFF | Có Charge Off, đưa chênh lệch sang G/L |

Chọn mã phù hợp, mô tả kết quả mong đợi và hậu quả nếu nhầm RC_OFF. Không suy thêm quyền hoặc tài khoản ngoài dữ kiện.

### Bài 5 — Credit memo sau thanh toán đủ

Invoice 150 đã được trả đủ 150 và clearing. Sau đó post CM 12 hợp lệ; chưa hoàn và không có invoice khác.

Tính customer balance, ngân hàng tăng ròng và doanh thu sau điều chỉnh. Nếu hoàn thực tế 12 đúng quy trình, các chỉ tiêu thay đổi thế nào? Chỉ tạo đề nghị hoàn có chứng minh ngân hàng đã giảm không?

### Bài 6 — Tolerance giả định

Invoice 100, nhận 99,96. Các điều kiện khác của chính sách được giả định đã thỏa; phải đồng thời qua bốn ngưỡng:

| Nhóm | Ngưỡng tiền | Ngưỡng tỷ lệ |
|---|---:|---:|
| Customer | 0,10 | 0,05% của 100 |
| Employee | 0,08 | 0,10% của 100 |

Tính chênh lệch, ngưỡng tỷ lệ và đánh giá số học. Nếu nhận 99,94, kết luận đổi thế nào? Kết quả tolerance có tự là căn cứ phát hành credit memo không?

### Bài 7 — Giảm trùng

Invoice 90, nhận 84, thiếu 6. Người dùng charge off 6 khi chưa có quyết định. Sau đó bộ phận bán hàng post CM 6 cho cùng khoản. Không có tiền khác.

Tính AR cuối, tiền thực nhận và tổng giảm ngoài tiền thu. Vì sao không kết luận khách trả thừa 6? Cần xem gì trước sửa?

## 14. Tự đối chiếu

### Đối chiếu Bài 1

| Câu | Kết luận | Lý do |
|---|---|---|
| 1 | Sai | Request chưa chứng minh CM đã post FI |
| 2 | Đúng | +100 - 90 = +10, hai item còn mở theo partial |
| 3 | Sai | Residual giữ phần tiếp tục phải thu |
| 4 | Sai | Case theo dõi cùng khoản, không tạo Nợ thêm |
| 5 | Sai | Phải xem Charge Off và cấu hình, không chỉ tên |
| 6 | Sai | Case có thể đóng sau bác khiếu nại trong khi nợ vẫn còn |

### Đối chiếu Bài 2

Nhận tiền/residual theo mô hình cân đối:

| Nợ | Có | Số tiền |
|---|---|---:|
| Ngân hàng | — | 184 |
| Customer residual | — | 16 |
| — | Customer clearing invoice gốc | 200 |

CM: Nợ tài khoản điều chỉnh doanh thu 11/Có customer 11. Thu cuối: Nợ ngân hàng 5/Có customer 5.

| Thời điểm | Ngân hàng lũy kế | AR Nợ | Doanh thu sau điều chỉnh |
|---|---:|---:|---:|
| Sau thu 184 | 184 | 16 | 200 |
| Sau CM 11 | 184 | 5 | 189 |
| Sau thu thêm 5 | 189 | 0 | 189 |

Sau CM, tập mở theo đề là residual +16 và CM -11, tổng +5. Không tự đổi giá trị residual thành 5 nếu chưa có chứng từ thay thế.

Write-off thêm 11 sẽ giảm trùng phần đã giải quyết bằng CM. Bằng chứng gồm quyết định, CM post đúng nguồn/khách, receipt 5, clearing và kết quả case liên quan. Trạng thái case riêng lẻ chưa đủ chứng minh hết nợ.

### Đối chiếu Bài 3

| Nhánh | Item còn mở | AR |
|---|---|---:|
| Partial | Invoice +80 và payment -65 | +15 |
| Residual | Residual mới +15, item gốc clearing theo phương pháp | +15 |

Nếu giữ cả hai dòng partial và thêm residual +15 độc lập, tổng thành 80 - 65 + 15 = 30. Phần thiếu bị ghi lặp. Phải dùng quy trình thay đổi/clearing thích hợp, không chỉ thêm Nợ 15.

### Đối chiếu Bài 4

RC_KEEP phù hợp mục tiêu. Ngân hàng tăng 54, residual phải thu 6, không xóa 6 sang G/L chỉ vì đang điều tra.

RC_OFF theo tác động đề cho có thể đưa 6 vào G/L và giải quyết AR đủ 60, khác ý định giữ quyền thu. Nếu đã post nhầm, phải đọc đối ứng và clearing thực tế; sửa tên lý do trong báo cáo không tự đổi bút toán.

### Đối chiếu Bài 5

~~~text
Customer = 150 - 150 - 12 = -12
Ngân hàng tăng lũy kế = 150
Doanh thu sau điều chỉnh = 150 - 12 = 138
~~~

Customer có số Có 12 cần giải quyết, chưa có tiền hoàn ra theo dữ kiện. Sau hoàn thực tế, logic Nợ customer 12/Có ngân hàng 12 đưa customer về 0; ngân hàng tăng ròng còn 138, doanh thu vẫn 138.

Đề nghị hoàn chưa chứng minh tiền đã ra. Cần trạng thái thanh toán và bằng chứng ngân hàng/tài khoản trung gian theo quy trình.

### Đối chiếu Bài 6

~~~text
Chênh lệch = 100 - 99,96 = 0,04
Ngưỡng tỷ lệ customer = 100 × 0,05% = 0,05
Ngưỡng tỷ lệ employee = 100 × 0,10% = 0,10
~~~

0,04 nằm trong cả 0,10; 0,05; 0,08; 0,10. Theo giả định các điều kiện khác đều thỏa, số học đạt ngưỡng của bài.

Nhận 99,94 tạo chênh lệch 0,06, vượt ngưỡng customer theo tỷ lệ 0,05 nên không thỏa đồng thời.

Tolerance không tự là căn cứ phát hành CM. Credit memo cần lý do điều chỉnh hợp lệ; tolerance chỉ giải thích điều kiện xử lý chênh lệch của thiết kế.

### Đối chiếu Bài 7

~~~text
AR = 90 - 84 - 6 charge-off - 6 CM = -6
Tiền thực nhận = 84
Giảm ngoài tiền thu = 6 + 6 = 12
~~~

Khách chỉ chuyển 84. Số Có 6 xuất hiện do cùng phần thiếu bị giảm hai lần, không chứng minh đã trả thừa thật.

Xem quyết định, nguồn CM, reason code/tài khoản charge-off, clearing, case và kỳ trước khi sửa. Không hoàn 6 chỉ vì thấy credit balance khi chưa hiểu nguyên nhân; không tạo invoice hoặc doanh thu giả để triệt số dư.

## 15. Tiêu chí hoàn thành

Một khoản chênh lệch được xử lý rõ khi đi theo được từ invoice tới tiền nhận, căn cứ, quyết định và chứng từ giải quyết. Người tiếp nhận phải trả lời được phần nào còn phải thu, phần nào giảm bằng CM, phần nào write-off hợp lệ và item nào đã clearing.

Với ca chính: invoice 120, tiền nhận tổng 112, CM 8 và AR bằng 0; không có write-off trùng. Case phản ánh đúng kết luận và quan hệ chứng từ. Với ca bị bác nhưng chưa trả, hồ sơ điều tra có thể hoàn tất trước khi công việc thu nợ kết thúc; cần giữ rõ hai trạng thái.

