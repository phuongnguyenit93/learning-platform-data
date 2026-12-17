# Phân biệt hóa đơn FI trực tiếp với hóa đơn mua hàng có tham chiếu MM

## Mục tiêu và giới hạn của bài

Một hóa đơn đã được post qua mua hàng vẫn tạo công nợ trong FI. Vì vậy, phân biệt “hóa đơn FI trực tiếp” và “hóa đơn MM” là phân biệt **nguồn xử lý, dữ liệu tham chiếu và cơ chế kiểm tra**, không phải chia thành một loại có kế toán và một loại không có kế toán.

Bài này thuộc phạm vi SAP Functional: đọc dữ liệu nhà cung cấp, tài khoản và PO; kiểm tra quan hệ giữa hóa đơn, nhận hàng và chứng từ kế toán; giải thích vì sao khoản phải trả hoặc GR/IR xuất hiện. Mục tiêu thực hành là chọn đúng luồng nhập và nhận diện đúng chứng từ đã tồn tại, tránh nhập lại cùng hóa đơn qua hai luồng.

Sau bài học, người học có thể:

- Nhận diện hóa đơn được ghi trực tiếp trong Accounts Payable và hóa đơn được xử lý bằng Logistics Invoice Verification.
- Phân biệt tham chiếu PO/GR thực sự với số PO được ghi trong text, assignment hoặc tài liệu đính kèm.
- Giải thích vì sao cả hai luồng đều có thể tạo dòng công nợ nhà cung cấp.
- Đọc đúng bút toán chi phí, tồn kho và GR/IR theo điều kiện nghiệp vụ.
- Tìm nguồn của một FI document và đối chiếu ngược tới invoice MM, PO item hoặc hồ sơ duyệt chi phù hợp.
- Nhận ra ngoại lệ: hóa đơn không có PO vẫn có thể được tạo trong Logistics Invoice Verification.

Các ví dụ dùng dữ liệu giả lập, VND và giả định không thuế, không ngoại tệ, không tạm ứng, không chiết khấu, không chi phí giao hàng, không thanh toán và không đảo, trừ khi đề bài nói khác. Việc loại trừ giúp nhìn rõ nguồn bút toán; không biểu thị cách xác định nghĩa vụ thuế hay chính sách kế toán của một doanh nghiệp cụ thể.

Logic chính áp dụng cho SAP S/4HANA; khi nói tới giao dịch SAP GUI, đó là điểm vào quen thuộc ở ECC và nhiều hệ thống on-premise/Private Edition. Public Edition dùng các ứng dụng và phạm vi được cung cấp theo release, role và cấu hình. Không mặc định mọi tên ứng dụng hoặc mọi chức năng đều hiện diện trong mọi hệ thống.

## 1. Ba câu hỏi cần tách riêng

Khi nhìn một hóa đơn, hãy hỏi theo ba trục:

| Trục phân loại | Câu hỏi | Ví dụ trả lời |
|---|---|---|
| Nguồn xử lý | Hóa đơn được tạo trực tiếp trong FI/AP hay từ Logistics Invoice Verification? | FI trực tiếp; invoice MM/LIV |
| Tham chiếu nghiệp vụ | Có liên kết tới PO item, GR hoặc chứng từ mua hàng liên quan không? | Có PO item; không PO; có dòng G/L bổ sung |
| Trạng thái | Đã post actual hay mới được lưu, park hoặc simulate? | Posted; parked; held; draft |

Ba trục này không thay thế cho nhau. “Không thấy PO” không tự trả lời nguồn xử lý. “Có FI document” không tự trả lời có invoice MM hay không. “Có số chứng từ” không tự trả lời đã post hay chưa.

### 1.1. Hóa đơn FI trực tiếp

Trong phạm vi bài, đây là hóa đơn được nhập như một nghiệp vụ Accounts Payable trong Financial Accounting, không dựa vào cơ chế phân bổ/đối chiếu PO item của Logistics Invoice Verification. Người nhập xác định các dòng đối ứng phù hợp, chẳng hạn tài khoản chi phí và cost center, rồi post dòng công nợ nhà cung cấp.

Ứng dụng Create Incoming Invoices được SAP mô tả cho việc tạo supplier invoice hoặc credit memo không có PO trong Financial Accounting, ví dụ chi phí tiện ích hoặc văn phòng phẩm. [SAP Help — Create Incoming Invoices, SAP S/4HANA on-premise](https://help.sap.com/docs/SAP_S4HANA_ON-PREMISE/3cb1182b4a184bdd93f8d62e3f1f0741/ff26d53af3274a6b9d8a59be00a493a4.html?locale=en-US).

Luồng này vẫn cần kiểm soát: đúng supplier, đúng company code, tài khoản được phép sử dụng, đối tượng chi phí phù hợp, chứng từ gốc, phê duyệt và kiểm tra trùng. “Trực tiếp” nói về cách ghi nhận; không có nghĩa được bỏ quy trình mua hàng của tổ chức.

### 1.2. Hóa đơn mua hàng có tham chiếu MM

Đây là hóa đơn được xử lý qua Logistics Invoice Verification, có phân bổ thực sự tới chứng từ mua hàng, thường là PO item và các dữ liệu nhận hàng liên quan. Hệ thống dùng dữ liệu mua hàng để đề xuất các dòng cần kiểm tra, đồng thời cập nhật thông tin tích hợp khi post.

Khi post invoice cho vật tư với PO reference, SAP tạo invoice document và accounting document; dữ liệu mua hàng và FI được cập nhật. Việc kiểm tra dựa vào lượng, giá và thông tin PO/GR, còn thanh toán công nợ là bước của Financial Accounting. [SAP Learning — Entering an Invoice for Stock Material](https://learning.sap.com/courses/business-processes-in-sap-s-4hana-sourcing-and-procurement/entering-an-invoice-for-stock-material_c5215178-39f9-4023-8c54-2a8976f9566a).

Do đó, câu “đây là invoice MM nên không có FI” là sai. Cách nói chính xác hơn là: “FI document này có nguồn từ invoice được post qua MM/LIV”.

### 1.3. Không có PO vẫn có thể là invoice MM

SAP cho phép nhập invoice không tham chiếu PO trong Create Supplier Invoice – Advanced/MIRO, với các dòng G/L, material hoặc asset theo chức năng được kích hoạt và phạm vi hỗ trợ. Với dòng G/L nhập trực tiếp, không có cặp đối ứng GR/IR tự phát sinh như ở invoice PO thông thường. [SAP Learning — Entering Invoices Without Reference to a Purchase Order](https://learning.sap.com/courses/invoice-verification-in-sap-s-4hana/entering-invoices-without-reference-to-a-purchase-order).

Vì vậy, có ít nhất ba trường hợp cần phân biệt:

| Trường hợp | Nguồn xử lý | Quan hệ PO |
|---|---|---|
| FI trực tiếp | FI/AP | Không xử lý đối chiếu PO qua LIV |
| MM có tham chiếu | MM/LIV | Có phân bổ tới PO item/chứng từ mua hàng |
| MM không tham chiếu PO | MM/LIV | Không có PO reference cho phần nhập trực tiếp |

Bài tập hoặc quy trình chỉ nêu “non-PO invoice” mới mô tả trục tham chiếu. Muốn phân loại nguồn, phải biết nghiệp vụ được thực hiện bằng chức năng nào và có invoice MM liên quan hay không.

## 2. Bảng so sánh để sử dụng khi kiểm tra

Bảng dưới đây so sánh hai luồng chính. Các bút toán là dự kiến theo điều kiện, không phải mẫu duy nhất cho mọi hóa đơn.

| Tiêu chí | FI trực tiếp | MM có tham chiếu PO |
|---|---|---|
| Điểm xuất phát nghiệp vụ | Hồ sơ khoản phải trả được ghi trực tiếp trong kế toán | Hóa đơn cần đối chiếu với chuỗi mua hàng |
| Cơ sở xác định dòng đối ứng | Tài khoản và account assignment được nhập/chọn theo nghiệp vụ và kiểm soát FI | PO item, dữ liệu GR, account assignment và logic invoice verification |
| Đề xuất lượng/giá từ PO | Không có cơ chế đề xuất PO item của LIV trong luồng FI trực tiếp | Có dữ liệu đề xuất từ tham chiếu; người dùng vẫn phải kiểm tra |
| Đối chiếu mua–nhận–hóa đơn | Không tự có chỉ vì ghi một số PO vào text | Thực hiện theo nhánh và cấu hình PO/GR/IR |
| Chứng từ chính cần lần theo | FI accounting document và hồ sơ nguồn | MM invoice document cùng FI accounting document liên kết |
| PO history của invoice | Không coi text hoặc field chứa số PO là cập nhật invoice history qua LIV | Kiểm tra cập nhật ở đúng PO item theo trạng thái nguồn |
| Dòng supplier sau post thành công | Có thể ghi tăng công nợ | Có thể ghi tăng công nợ |
| Đối ứng trong ca đơn giản | Nợ chi phí phù hợp / Có supplier | Sau GR định giá: Nợ GR/IR / Có supplier |
| GR/IR | Không tự hình thành liên kết nhận hàng–hóa đơn của PO qua việc nhập FI trực tiếp | Thường tham gia trong ca GR có định giá; có nhánh khác |
| Kiểm tra sai lệch lượng/giá PO | Không tự có bộ kiểm tra LIV cho invoice này | Có kiểm tra theo thiết lập và dữ liệu tham chiếu |
| Thanh toán | Là bước tiếp theo | Cũng là bước tiếp theo trong FI/AP |
| Cách chứng minh nguồn | Xem thông tin nguồn của FI và nghiệp vụ tạo | Mở invoice MM, quan hệ nguồn/follow-on và PO item |
| Cách sửa khi đã post sai | Theo quy trình điều chỉnh/đảo của nguồn FI và trạng thái khoản mục | Theo quy trình nguồn LIV để giữ cập nhật tích hợp |

Trong Logistics Invoice Verification, SAP hỗ trợ tham chiếu tới PO, GR hoặc service entry; việc phân bổ giúp đề xuất các dòng và thực hiện các account postings tương ứng. Vì vậy “MM invoice” không đồng nghĩa chỉ dùng cho hàng nhập kho. [SAP Learning — Working with Logistics Invoice Verification, Private Edition](https://learning.sap.com/courses/exploring-foundations-of-logistics-invoice-verification-in-sap-s-4hana-cloud-private-edition/working-with-logistics-invoice-verification-1).

Một hóa đơn dịch vụ, chi phí văn phòng hoặc tài sản có thể đi qua luồng mua hàng nếu tổ chức đã tạo PO và quản lý nghiệm thu theo quy trình đó. Không chọn FI hay MM chỉ dựa vào mô tả “dịch vụ” hoặc “vật tư”.

## 3. Dấu hiệu nhận diện: bằng chứng mạnh và dấu hiệu gợi ý

### 3.1. Tham chiếu nghiệp vụ khác với một chuỗi ký tự

So sánh hai quan sát:

```text
Quan sát A:
FI document có header text: "Thanh toán theo PO 4500012345".
Không có bằng chứng invoice MM hoặc phân bổ PO item qua LIV.

Quan sát B:
Invoice document MM có purchasing document reference:
PO 4500012345 / item 10.
Từ invoice mở được FI follow-on document.
Từ PO item mở lại được invoice trong lịch sử/process flow phù hợp.
```

Quan sát A cho biết người nhập muốn mô tả liên hệ nghiệp vụ. Nó chưa chứng minh đã thực hiện invoice verification cho PO. Quan sát B thể hiện quan hệ có thể lần theo giữa các đối tượng của quy trình.

Tương tự, file PDF có in số PO không tự làm invoice trong SAP thành PO-based invoice. Phải kiểm tra hệ thống đã dùng số đó để phân bổ item hay chỉ lưu trong text/reference/attachment.

### 3.2. Xếp mức độ tin cậy khi phân loại

| Bằng chứng | Giá trị sử dụng |
|---|---|
| Quan hệ nguồn chính thức từ FI tới invoice MM, rồi tới PO/item | Bằng chứng mạnh về nguồn tích hợp |
| MM invoice thể hiện purchasing document reference và đúng item | Bằng chứng mạnh về tham chiếu |
| Quy trình tạo FI trực tiếp đã xác nhận, cùng FI source và hồ sơ gốc | Bằng chứng để phân loại FI trực tiếp |
| Tên ứng dụng hoặc transaction đã dùng | Hữu ích, cần đọc chức năng và chứng từ thực tế |
| Document type, số chứng từ, transaction hiển thị trong log | Dấu hiệu hỗ trợ, không tự quyết định mọi trường hợp |
| Dòng Nợ là chi phí hoặc GR/IR | Hữu ích để giải thích; một mình chưa đủ phân loại nguồn |
| Text có số PO, người nhập thuộc phòng AP, PDF có tên vật tư | Chưa đủ phân loại |

Document type và number range được cấu hình. Không dùng “KR luôn là FI, RE luôn là MM” như điều kiện cần và đủ; cũng không dự đoán loại chứng từ bằng hai chữ số đầu của document number.

Một invoice mua hàng account-assigned, không có GR định giá, có thể ghi Nợ chi phí tại IR. Ngược lại, việc ai đó nhập một dòng G/L có vai trò GR/IR không tự tạo ra invoice verification của PO. Mẫu Nợ/Có cần được đọc cùng nguồn và tham chiếu.

### 3.3. Ghi đủ khóa để người khác mở lại

| Đối tượng | Khóa cần giữ trong phiếu kiểm tra |
|---|---|
| FI accounting document | Company code + document number + fiscal year |
| MM invoice document | Invoice document number + document year |
| PO item | Purchasing document number + item number |
| Material document khi cần đối chiếu GR | Material document number + year + item |
| Hóa đơn do supplier phát hành | Reference/invoice number theo chứng từ gốc, supplier và ngày |

Hai số invoice MM và FI khác nhau không phải lỗi. Supplier invoice number trên bản gốc cũng không phải mặc nhiên là số FI document.

Nếu cần so sánh ở một kỳ cụ thể, ghi posting date và mốc chốt. Document date và posting date có thể khác nhau; một invoice ngày 30/11 được post ngày 02/12 không thuộc actual tháng 11 chỉ vì bản gốc ghi ngày 30/11.

## 4. Dữ liệu chủ và điều kiện cần kiểm tra

### 4.1. Phần chung ở FI/AP

Cả hai luồng đều cần dữ liệu supplier và company code phù hợp để ghi công nợ. Posting vào supplier subledger cập nhật G/L liên quan đồng thời; không ghi thêm một bút toán phải trả thủ công chỉ để “đưa số từ MM sang FI”. [SAP Learning — Examining the Finance Process](https://learning.sap.com/courses/navigating-integrated-erp-processes-in-the-sap-autonomous-enterprise/examining-the-finance-process_e7eb8b9e-aae7-479a-93e4-bcc41c8edf4f).

Các thông tin cần đối chiếu gồm:

- Supplier/invoicing party đúng pháp nhân và đúng company code.
- Dữ liệu supplier trong company code, reconciliation account và điều kiện thanh toán.
- G/L account và account assignment phù hợp với bản chất chi phí/tài sản hoặc vai trò tài khoản.
- Ngày post, kỳ mở và tiền tệ.
- Tax code, withholding tax và dữ liệu địa phương khi nghiệp vụ thực tế có yêu cầu.
- Reference của hóa đơn gốc, số tiền và kiểm tra trùng.
- Quyền nhập, phê duyệt và post của quy trình áp dụng.

SAP phân biệt general data của supplier, dữ liệu theo company code và dữ liệu theo purchasing organization. Reconciliation account và payment terms thuộc ví dụ dữ liệu company code, còn purchasing data có các thông tin riêng của tổ chức mua hàng. Một supplier tồn tại chưa chứng minh đã đủ mọi phạm vi dữ liệu để thực hiện cả FI lẫn mua hàng. [SAP Help — Required Organizational Units, Create Supplier Master](https://help.sap.com/docs/s4hana-best-practices/create-supplier-master-bne-56ccaf9fbaf5bc19a4cd462421191488/required-organizational-units).

### 4.2. Phần bổ sung cho invoice có tham chiếu MM

| Nhóm dữ liệu | Kiểm tra cụ thể |
|---|---|
| PO/item | Đúng vật tư/dịch vụ, supplier, lượng, đơn vị, giá và price unit |
| Phạm vi tổ chức | Company code, plant, purchasing organization liên quan |
| Account assignment | Stock hay tiêu dùng; cost center/order/asset hoặc đối tượng phù hợp |
| GR/nhận dịch vụ | Đã nhận, nhận từng phần, đã đảo hay chưa; đúng chứng từ tham chiếu |
| Điều kiện invoice verification | PO-based hay GR-based, có yêu cầu GR, có non-valuated GR không |
| Lịch sử invoice | Đã có invoice/credit memo/subsequent debit hoặc chứng từ đang xử lý chưa |
| Số tiền đề xuất | Lượng được đề xuất, số tiền expected và khác biệt với invoice gốc |

Không coi giá trị được hệ thống đề xuất là xác nhận cuối cùng. Dữ liệu đề xuất phản ánh PO, lịch sử và quy tắc phân bổ; supplier có thể gửi sai giá, sai lượng hoặc invoice chỉ một phần. Người dùng phải so với chứng từ thực tế trước khi Post.

Nếu terms of payment ở invoice khác dự kiến, kiểm tra nguồn đề xuất và giá trị đã được chấp nhận trên invoice. Không kết luận hai luồng luôn có cùng terms chỉ vì cùng supplier; PO và dữ liệu company code có thể chứa điều kiện khác nhau.

## 5. Hai ca chuẩn: cùng ghi công nợ, khác nguồn và đối ứng

Hai ca A và B dưới đây độc lập. Cùng số tiền 3.000.000 VND chỉ nhằm giúp so sánh; không cộng chúng thành một hóa đơn. Tên tài khoản biểu thị vai trò, không phải số G/L bắt buộc.

### 5.1. Ca A — Ghi hóa đơn FI trực tiếp cho chi phí

Doanh nghiệp có hồ sơ khoản chi tiện ích đã được xác nhận theo quy trình cho phép ghi FI trực tiếp. Supplier S-UTILITY gửi invoice U-2026-1201 trị giá 3.000.000 VND. Company code V100; chi phí gắn cost center CC-ADMIN. Không có PO mua hàng cho nghiệp vụ này, không có GR và không có bút toán nhận hàng trước đó.

Kế toán dùng chức năng nhập supplier invoice trong FI/AP, kiểm tra tài khoản chi phí, cost center và dữ liệu header, rồi post thành công.

| Bút toán FI trực tiếp trong ca A | Nợ (VND) | Có (VND) |
|---|---:|---:|
| Chi phí tiện ích, CC-ADMIN | 3.000.000 | 0 |
| Supplier S-UTILITY | 0 | 3.000.000 |
| Tổng | 3.000.000 | 3.000.000 |

SAP minh họa việc post vendor invoice trực tiếp trong AP bằng dòng Có supplier, cập nhật reconciliation account, và dòng Nợ tài khoản đối ứng như chi phí có cost center. Đối ứng còn phụ thuộc loại nghiệp vụ; không phải mọi hóa đơn FI trực tiếp đều là chi phí văn phòng. [SAP Learning — Managing Accounts Payable](https://learning.sap.com/courses/exploring-end-to-end-business-processes-in-sap/managing-accounts-payable_dcb7da7b-c24c-48d9-8b12-73c44bb6e988).

Bộ bằng chứng của ca A:

| Nội dung | Ví dụ dữ liệu đã kiểm tra |
|---|---|
| Hóa đơn gốc | Supplier S-UTILITY, reference U-2026-1201, 3.000.000 VND |
| Nguồn xử lý | Nghiệp vụ invoice FI/AP trực tiếp được xác nhận |
| Chứng từ actual | V100 / 1900001201 / 2026, trạng thái posted |
| Dòng đối ứng | Chi phí tiện ích đúng cost center |
| Dòng supplier | Có 3.000.000 VND |
| Quan hệ MM | Không có invoice MM hoặc phân bổ PO qua LIV trong ca đã cho |
| Thanh toán | Chưa có trong phạm vi dữ kiện |

Kết luận: đây là FI trực tiếp, đã ghi chi phí và khoản phải trả. Không cần tìm một material document không thuộc quy trình này để chứng minh hóa đơn hợp lệ. Tuy nhiên vẫn phải có hồ sơ xác nhận chi phí và thẩm quyền phù hợp.

### 5.2. Ca B — Hóa đơn MM tham chiếu PO sau GR có định giá

Company code V100 đặt mua 10 EA vật tư stock MAT-10 qua PO 4500010200 item 10. Giá 300.000 VND/EA, giá chuẩn cũng bằng giá PO. GR 10 EA được post có định giá, không có chênh lệch giá. Sau đó supplier S-MATERIAL gửi invoice M-2026-1202 cho đủ 10 EA, tổng 3.000.000 VND.

Ca B có hai sự kiện kế toán cần đọc riêng.

| Sự kiện | Nợ | Có |
|---|---|---|
| GR 10 EA có định giá | Tồn kho 3.000.000 | GR/IR 3.000.000 |
| Post IR qua LIV, tham chiếu PO item | GR/IR 3.000.000 | Supplier 3.000.000 |

Luồng procure-to-pay tích hợp MM và AP; trong nhánh minh họa có GR định giá, GR và invoice tạo các bút toán khác nhau với GR/IR làm tài khoản trung gian. [SAP Learning — Exploring the Procure-to-Pay Process](https://learning.sap.com/courses/explaining-payables-invoice-processing/exploring-the-procure-to-pay-process_d7a4061e-3d6a-44ff-bab5-e548bc258dfc).

Các khóa giả lập để luyện lần theo:

```text
PO: 4500010200 / item 10
  GR: material document 5000010200 / 2026 / item 1
    FI của GR: V100 / 4900010200 / 2026, posted

  IR: MM invoice 5100010200 / 2026, posted
    Purchasing reference: 4500010200 / item 10
    FI của IR: V100 / 5100010300 / 2026, posted
```

Ở cuối chuỗi, với giả định chưa xuất kho và chưa thanh toán:

| Vai trò tài khoản | Phần phát sinh thuần của ca B |
|---|---:|
| Tồn kho | Nợ 3.000.000 |
| GR/IR | 0 |
| Supplier | Có 3.000.000 |

Không ghi thêm Nợ chi phí 3.000.000 khi nhập invoice chỉ vì “hóa đơn nào cũng phải có chi phí”. Trong ca stock này, tồn kho đã được ghi nhận ở GR và IR đối ứng GR/IR. Việc ghi nhận chi phí tiêu dùng vật tư là nghiệp vụ khác, không nằm trong dữ kiện hiện tại.

### 5.3. So hai ca bằng câu hỏi đúng

| Câu hỏi | Ca A | Ca B |
|---|---|---|
| Có FI posted không? | Có | Có, từ GR và từ invoice |
| Invoice tạo công nợ supplier bao nhiêu? | 3.000.000 | 3.000.000 |
| Nguồn của FI invoice là gì? | Nhập FI/AP trực tiếp | Invoice MM/LIV |
| Có phân bổ PO item thực sự không? | Không trong ca này | Có |
| Có GR/IR trong chuỗi không? | Không trong ca này | Có |
| Có thể kết luận supplier đã nhận tiền chưa? | Chưa | Chưa |
| Cần mở gì để giải thích invoice? | FI source, dòng kế toán, hồ sơ gốc | Invoice MM, PO/item, GR và FI follow-on |

Hai khoản công nợ bằng nhau không có nghĩa hai quy trình có thể thay thế tùy ý. Khác biệt nằm ở kiểm soát nguồn, các dữ liệu được đối chiếu và cách cập nhật phần mua hàng.

## 6. Vì sao nhập FI trực tiếp cho một invoice đã thuộc chuỗi PO có thể gây sai?

Xét một ca độc lập: PO stock đã nhận đủ hàng và GR có định giá 3.000.000 VND. Lúc này dữ liệu actual đúng là:

```text
Nợ tồn kho   3.000.000
Có GR/IR     3.000.000
```

Supplier gửi invoice đúng 3.000.000. Người nhập không dùng PO reference trong LIV mà post FI trực tiếp:

```text
Nợ chi phí   3.000.000
Có supplier  3.000.000
```

Bút toán FI này cân Nợ/Có và tạo công nợ, nhưng không thực hiện đối chiếu invoice của PO trong ca đã nêu.

| Chỉ tiêu sau lần nhập FI trực tiếp | Kết quả quan sát |
|---|---|
| Tồn kho | Vẫn Nợ 3.000.000 từ GR |
| GR/IR | Vẫn Có 3.000.000 |
| Chi phí | Bị ghi thêm Nợ 3.000.000 theo dòng FI đã nhập |
| Supplier | Có 3.000.000 |
| Invoice history của PO | Chưa có invoice LIV phù hợp trong dữ kiện |
| Ý nghĩa | Cân kế toán nhưng chuỗi nghiệp vụ chưa được xử lý đúng |

Không sửa bằng cách lập tức nhập thêm cùng invoice qua MM. Nếu làm vậy mà không xử lý chứng từ sai, supplier có thể bị ghi thêm Có 3.000.000, thành 6.000.000. Hệ thống có thể cảnh báo trùng tùy thiết lập và dữ liệu nhập, nhưng người dùng vẫn phải nhận diện nguy cơ và kiểm tra chứng từ đã tồn tại.

Cũng không tự ghi Nợ GR/IR/Có chi phí để “sửa số dư” rồi coi PO đã được invoice verification. Một bút toán tổng hợp không tự tạo invoice MM và không thay thế các cập nhật nghiệp vụ của nguồn.

Hướng xử lý ở vai trò Functional:

1. Xác nhận cùng hóa đơn gốc bằng supplier, reference, ngày, tiền tệ, số tiền và nội dung.
2. Thu thập khóa FI đã post sai, trạng thái supplier item và mọi payment/clearing liên quan.
3. Mở PO item để xác nhận GR, lịch sử invoice và phần thực sự còn cần xử lý.
4. Thống nhất cách điều chỉnh theo quy trình nguồn, quyền và kỳ kế toán; chưa post thêm bản sao.
5. Sau xử lý, kiểm tra lại cả supplier, GR/IR và invoice history, không chỉ một số dư.

Đây là quy trình xác minh và phối hợp, không phải chỉ dẫn hủy một chứng từ cụ thể trên production. Nếu invoice đã được thanh toán hoặc clearing, điều kiện xử lý sẽ khác invoice còn mở.

### Kiểm tra trùng phải dựa vào cấu hình thực tế

SAP có cơ chế duplicate invoice check với các thuộc tính như supplier, company code, tiền tệ, số tiền, reference và ngày; việc kiểm tra, mức cảnh báo/lỗi và một số tiêu chí phụ thuộc master data và cấu hình. Tài liệu SAP ERP còn mô tả việc đối chiếu với chứng từ FI trong kiểm tra invoice entry. Không khẳng định FI và MM luôn tách rời kiểm tra trùng, cũng không giả định hệ thống chắc chắn chặn mọi bản sao. [SAP Help — Check for Duplication of Invoice Entry, SAP ERP 6.0 EHP8](https://help.sap.com/docs/sap_erp/98eed63ea3a544af84eb972dc68b0e84/a971b6531de6b64ce10000000a174cb4.html).

Trong thực hành kiểm thử, dùng cùng một hóa đơn gốc để xác nhận hành vi theo từng kênh được phép trong môi trường test. Không thay reference chỉ để vượt cảnh báo; việc đó làm mất dấu hiệu nhận diện cùng chứng từ.

## 7. Quy trình phân loại một chứng từ đã tồn tại

### Bước 1 — Xác định đúng hóa đơn gốc và phạm vi

Ghi supplier, reference của supplier, invoice date, số tiền, tiền tệ, company code và mốc cần kiểm tra. Nếu bản gốc có PO, ghi cả PO và item nếu xác định được.

Phân biệt hóa đơn gốc với credit memo, subsequent debit/credit và reversal. Hai bản scan giống nhau chưa đủ để đếm là hai hóa đơn độc lập; một reference giống nhau cũng chưa đủ tự kết luận trùng khi các supplier hoặc pháp nhân khác nhau.

### Bước 2 — Mở FI bằng khóa đầy đủ và đọc trạng thái

Mở accounting document hoặc supplier item được cấp quyền. Đọc:

- Company code, fiscal year, document number và posting date.
- Supplier và amount trong cùng currency type/góc nhìn.
- Trạng thái posted, reversed hoặc các trạng thái khác.
- Dòng đối ứng, account assignment và thông tin nguồn.
- Payment block, open/cleared status nếu đang kiểm tra công nợ.

Không phân loại chỉ từ supplier line. Cả FI trực tiếp và MM invoice đều có thể có dòng supplier.

### Bước 3 — Lần theo nguồn thay vì dừng ở FI

Nếu FI có nguồn từ invoice MM, mở invoice MM bằng điều hướng nguồn/follow-on hoặc chức năng liên quan. Đọc invoice document/year, trạng thái và purchasing document references.

Nếu nguồn là FI trực tiếp được xác nhận, đối chiếu hồ sơ khoản chi, tài khoản và account assignment theo quy trình đó. Không suy “không mở được invoice MM” thành “chắc chắn FI trực tiếp” khi có thể thiếu quyền hoặc thiếu khóa.

Nếu nguồn được tạo qua interface, import hoặc automation, tên người tạo hoặc transaction trên màn hình có thể không đủ để biết nghiệp vụ. Kiểm tra thông tin nguồn và chức năng tích hợp; kết luận theo đối tượng được tạo, không theo việc có ai gõ thủ công hay không.

### Bước 4 — Kiểm tra quan hệ PO ở cấp item

Đối với invoice MM có PO reference:

1. Mở đúng PO item từ invoice.
2. Đối chiếu lượng và giá của invoice với PO cùng lịch sử liên quan.
3. Mở GR hoặc chứng từ nghiệm thu khi nhánh nghiệp vụ yêu cầu.
4. Nhận diện invoice từng phần, credit memo, reversal và chứng từ chưa posted.
5. So FI follow-on với ảnh hưởng dự kiến của nhánh đó.

SAP mô tả việc phân bổ invoice bằng PO/scheduling agreement, delivery note, service entry sheet và các lựa chọn khác; lựa chọn phân bổ dẫn đến các item được đề xuất. Có thể người nhập bắt đầu từ delivery note nhưng cuối cùng invoice vẫn gắn với PO item. [SAP Help — Entering Invoices with Purchase Order Reference, SAP S/4HANA on-premise](https://help.sap.com/docs/SAP_S4HANA_ON-PREMISE/af9ef57f504840d2b81be8667206d485/8d6fb6531de6b64ce10000000a174cb4.html).

Vì vậy, “người nhập không gõ trực tiếp số PO” chưa chứng minh invoice không tham chiếu PO. Xem quan hệ sau phân bổ.

### Bước 5 — Kết luận nguồn, tham chiếu và trạng thái riêng

Dùng mẫu:

```text
Phạm vi: company code ..., mốc chốt ..., tiền tệ ...
FI: company code/document/fiscal year ...
Nguồn xử lý: FI trực tiếp / MM-LIV / chưa xác minh ...
Invoice MM nếu có: document/year ...
Tham chiếu mua hàng: PO/item hoặc không có PO reference ...
Trạng thái actual: posted / chưa post / reversed ...
Ảnh hưởng: đối ứng ..., supplier ...
Thanh toán: chưa kiểm tra / còn mở / đã clearing có bằng chứng ...
Giới hạn: thiếu quyền hoặc dữ liệu nào ...
```

Một kết luận hợp lệ có thể là “invoice MM không có PO reference, dòng G/L trực tiếp, đã post”. Không cần ép mọi chứng từ vào hai nhãn “FI không PO” và “MM có PO” nếu bằng chứng chỉ ra nhánh thứ ba.

## 8. Chọn luồng trước khi nhập hóa đơn mới

Trước khi nhập, xác định khoản chi thuộc quy trình nào đã được tổ chức phê duyệt. Một invoice có PO trên bản gốc cần được kiểm tra với bộ phận mua hàng nếu PO không tìm thấy, chưa nhận hàng hoặc dữ liệu không khớp. Không tự chuyển sang FI trực tiếp chỉ để bỏ lỗi hoặc tránh chờ GR.

| Tình huống | Việc cần làm |
|---|---|
| Có PO và invoice thuộc phần mua hàng đó | Dùng quy trình invoice verification thích hợp; kiểm tra PO/item và dữ liệu nhận |
| Không có PO, chính sách cho phép FI trực tiếp | Chuẩn bị dữ liệu FI, tài khoản, account assignment và hồ sơ duyệt |
| Không có PO, tổ chức sử dụng MM invoice không tham chiếu | Dùng đúng chức năng MM được triển khai, nhận diện đây vẫn là nguồn LIV |
| Có PO nhưng invoice gồm khoản ngoài PO | Xác định phần thuộc PO và khoản bổ sung theo quy trình; không tự gộp tất cả vào một dòng |
| Chưa xác định invoice đã được nhập ở đâu chưa | Tra cứu và đối chiếu trước khi tạo mới |
| Không có quyền/ứng dụng dự kiến | Làm rõ quyền hoặc quy trình thay thế được cho phép; không chọn nguồn khác chỉ vì dễ truy cập |

Tên ứng dụng không phải bản đồ một–một của hai loại invoice. Ở Public Edition, Create Supplier Invoice (F0859) hỗ trợ invoice có hoặc không có PO reference; Create Supplier Invoice – Advanced là chức năng MIRO trong phạm vi được cung cấp. Các ứng dụng invoice và các tính năng cụ thể cần được kiểm tra theo release. [SAP Help — Create Supplier Invoice, Public Edition](https://help.sap.com/docs/SAP_S4HANA_CLOUD/0e602d466b99490187fcbb30d1dc897c/01060a2e758f4e8a9d4a7cf07b0ce323.html?workflow-scenario=WS00800251).

Ở SAP GUI của các hệ thống cho phép, FB60 là điểm vào quen thuộc cho invoice FI trực tiếp; MIRO là Logistics Invoice Verification. F-43 cũng là giao dịch nhập supplier invoice trong FI ở các phạm vi truyền thống. Chỉ dùng những giao dịch được hệ thống và vai trò hỗ trợ; không lấy tên tile rút gọn làm bằng chứng cuối cùng về nguồn của một chứng từ.

Bảng tính năng của SAP tách các ứng dụng như F0859, MIRO, MIR7 và FB60 theo chức năng hỗ trợ. Khi thiết kế test, đối chiếu đúng ứng dụng và release thay vì giả định mọi tính năng của MIRO đều có trong F0859 hoặc FB60. [SAP Help — Basic Features for Supplier Invoices, Public Edition](https://help.sap.com/docs/SAP_S4HANA_CLOUD/0e602d466b99490187fcbb30d1dc897c/0bb08d1f74cb44ed807f215496c443a1.html).

## 9. Các ngoại lệ dễ làm phân loại sai

### 9.1. Invoice có dòng Nợ chi phí vẫn có thể là MM

Với PO mua tiêu dùng có account assignment, cách ghi nhận phụ thuộc GR có định giá hay không và điều kiện của item.

| Nhánh giản lược, đúng giá và không thuế | Tại GR | Tại IR |
|---|---|---|
| Account-assigned, GR có định giá | Nợ chi phí / Có GR/IR | Nợ GR/IR / Có supplier |
| Account-assigned, GR không định giá hợp lệ | Chưa có actual FI của GR | Nợ chi phí / Có supplier |

Tài liệu SAP ERP mô tả các khác biệt này cho PO có account assignment. Không áp cờ non-valuated GR tùy ý cho mọi stock PO và không suy Nợ chi phí tại IR đồng nghĩa nguồn FI trực tiếp. [SAP Help — Invoices for Purchase Orders with Account Assignment, SAP ERP](https://help.sap.com/docs/SAP_ERP_SPV/98eed63ea3a544af84eb972dc68b0e84/d339b953495bb44ce10000000a174cb4.html).

Ví dụ độc lập: invoice 1.500.000 VND cho PO tiêu dùng có GR không định giá hợp lệ, đã được xử lý qua LIV. FI ghi Nợ chi phí 1.500.000/Có supplier 1.500.000. Bút toán nhìn giống ca FI trực tiếp về hai vai trò tài khoản, nhưng nguồn vẫn là MM invoice và có PO reference thực sự.

Kết luận phải dựa vào source và reference. Không chọn một cặp tài khoản làm “dấu vân tay” tuyệt đối cho loại hóa đơn.

### 9.2. Invoice MM không PO không tự tạo nhận hàng

Một invoice nhập qua chức năng LIV không PO có thể ảnh hưởng tài khoản trực tiếp theo chức năng được hỗ trợ, nhưng không nên coi nó là bằng chứng vật tư đã được nhận theo một PO.

SAP có ví dụ Public Edition về post supplier invoice không PO vào material account bằng Create Supplier Invoice – Advanced, với material, plant, amount và quantity được nhập ở phần tương ứng. Đây là chức năng invoice được nêu riêng, không phải quy trình post GR của một PO. [SAP Help — Example: Posting a Supplier Invoice to Material Account, Public Edition](https://help.sap.com/docs/SAP_S4HANA_CLOUD/0e602d466b99490187fcbb30d1dc897c/da59a0288eba4076adc0e96038442098.html).

Trong bài này không thực hiện direct posting vào material hoặc asset. Điểm cần nhớ là tên phân hệ và việc có PO không tương đương nhau; khi thấy nhánh như vậy, xem đúng hướng dẫn của chức năng và release trước khi dự kiến bút toán.

### 9.3. Park không phải posted; payment block không phải chưa post

Một hóa đơn MM có thể có MM invoice và FI document ở trạng thái parked, đồng thời có thông tin trong PO history, nhưng chưa phải account movements actual đã post. SAP phân biệt held, parked, saved as completed và posted; số chứng từ hoặc sự xuất hiện trong history không đủ để tính công nợ actual. [SAP Learning — Parking of Documents](https://learning.sap.com/courses/invoice-verification-in-sap-s-4hana/parking-of-documents).

Một hóa đơn đã post có thể bị payment block do variance vượt ngưỡng theo cấu hình. Khi đó đã có FI và khoản phải trả, còn thanh toán bị chặn. SAP mô tả việc vẫn post được trong một số trường hợp vượt upper tolerance nhưng invoice bị chặn thanh toán. [SAP Learning — Entering Invoices with Variances](https://learning.sap.com/courses/invoice-verification-in-sap-s-4hana/entering-invoices-with-variances-1).

| Quan sát | Có thể kết luận gì? |
|---|---|
| Simulation có Nợ/Có cân | Bút toán dự kiến cân; chưa chứng minh đã post |
| Có MM invoice number | Có đối tượng invoice; cần đọc trạng thái |
| Có FI parked document | Có dữ liệu FI ở trạng thái park; chưa tính như actual posted |
| Posted, payment blocked | Đã post; cần phân biệt việc giải phóng/thanh toán |
| Open supplier item | Còn mở tại góc nhìn/mốc chọn; không chứng minh nguồn FI trực tiếp hay MM |
| Cleared supplier item | Có trạng thái clearing cần lần theo; không phân loại nguồn invoice chỉ từ trạng thái này |

Khi báo cáo, dùng hai câu riêng: “nguồn invoice là...” và “trạng thái actual/thanh toán là...”. Cách viết này tránh câu mơ hồ “hóa đơn đang bị chặn nên chưa có kế toán”.

### 9.4. Một invoice có thể chứa nhiều loại dòng

Invoice có PO reference có thể có thêm các dòng G/L trực tiếp theo chức năng và quy trình được hỗ trợ. Việc thấy một dòng chi phí nhập tay không tự biến toàn bộ chứng từ thành FI trực tiếp.

Cần tách:

- Phần có phân bổ PO/item để đối chiếu lượng và giá.
- Phần G/L bổ sung để kiểm tra tài khoản, account assignment và phê duyệt.
- Các dòng thuế, chênh lệch hoặc chi phí liên quan theo cấu hình.
- Tổng supplier để khớp với tổng giá trị invoice sau khi tính đầy đủ các phần.

Với hóa đơn nhiều PO, phải kiểm tra từng item. Một phần đã nhận đủ không chứng minh các phần còn lại đã đủ điều kiện; tổng header khớp cũng có thể che hai chênh lệch ngược chiều ở các item.

### 9.5. Đảo và credit memo phải giữ quan hệ nguồn

Nếu invoice có nguồn MM, sử dụng quy trình hủy/credit memo của nguồn được cấp quyền để giữ cập nhật tích hợp. Không coi việc ghi một bút toán FI ngược dấu là đã hủy invoice MM.

SAP nêu rằng cancellation trong LIV tạo chứng từ đối ứng dựa trên invoice gốc; ảnh hưởng tài khoản khi đảo không phải lúc nào cũng giống hệt theo từng tài khoản, chẳng hạn khi stock coverage của vật tư moving average thay đổi. Việc clearing các dòng FI cũng cần được xem riêng. [SAP Learning — Handling Credit Memos and Reversals](https://learning.sap.com/courses/invoice-verification-in-sap-s-4hana/handling-credit-memos-and-reversals-1).

Bài phân loại chỉ yêu cầu đọc đủ nguồn, reversal link và ảnh hưởng thuần. Quyết định thực hiện đảo còn phụ thuộc kỳ, khoản mục đã clearing, quyền và quy trình xử lý của hệ thống.

## 10. Kiểm chứng trong môi trường thực hành

Không cần tạo một invoice mới trên production để học cách phân loại. Có thể dùng các chứng từ mẫu đã được chuẩn bị trong môi trường test hoặc dữ liệu chụp đủ khóa, nguồn và trạng thái.

### 10.1. Bộ bằng chứng tối thiểu cho hai luồng

| Nhóm kiểm tra | FI trực tiếp | MM có tham chiếu |
|---|---|---|
| Header | Supplier, reference, company code, ngày, tiền tệ, amount | Cùng nhóm thông tin; thêm invoice MM/year |
| Nguồn | Nghiệp vụ FI/AP được xác nhận | Nguồn invoice LIV được xác nhận |
| Tham chiếu | Hồ sơ khoản chi; không giả định PO history | PO/item, GR hoặc nghiệm thu theo nhánh |
| Account assignment | Tài khoản và đối tượng phù hợp | Account assignment từ PO/nhánh invoice, cộng các dòng nhập thêm nếu có |
| Actual | FI posted và các dòng | MM posted, FI follow-on posted và các dòng |
| Công nợ | Supplier item, trạng thái và mốc chốt | Tương tự |
| Chênh lệch | Giải thích với hồ sơ và tài khoản | Giải thích với PO/GR/IR và các dòng phụ |
| Trùng | Tra cứu hóa đơn gốc và các lần nhập | Tra cứu cả nguồn mua hàng và FI liên quan |

Đối chiếu trong cùng ledger và currency type khi dùng báo cáo kế toán. Không cộng một lần từ invoice MM và một lần từ FI rồi gọi đó là hai khoản phải trả: đó có thể là hai cách nhìn cùng một sự kiện invoice.

### 10.2. Một số kết luận nên tránh

| Câu kết luận quá sớm | Cách kiểm chứng phù hợp |
|---|---|
| “Có PO trong text nên đây là MM.” | Mở nguồn và purchasing document reference của invoice |
| “Nợ expense nên đây là FI trực tiếp.” | Kiểm tra account-assigned PO và trạng thái GR định giá |
| “Không có PO nên chắc chắn FB60.” | Kiểm tra có invoice MM không PO hay không |
| “Tổng Nợ bằng Có nên đã chọn đúng luồng.” | Kiểm tra nguồn, tài khoản, tham chiếu và lịch sử nghiệp vụ |
| “Không thấy trong màn hình này nên chứng từ không tồn tại.” | Kiểm tra khóa, hệ thống, bộ lọc, năm, quyền và nguồn khác |
| “MM invoice và FI khác số nên bị lệch.” | So quan hệ nguồn/follow-on, không đòi hai số bằng nhau |
| “Payment block nghĩa là chưa ghi sổ.” | Đọc invoice status và FI posted |
| “GR/IR bằng 0 nghĩa là supplier đã trả xong.” | Kiểm tra khoản mục supplier và chứng từ thanh toán/clearing |

Nếu thiếu bằng chứng, ghi “chưa xác minh được nguồn” và liệt kê thông tin còn thiếu. Không chuyển thiếu dữ liệu thành kết luận FI hay MM dựa vào thói quen của người nhập.

## 11. Bài tập phân loại và đối chiếu

### 11.1. Dữ kiện

Bài tập này độc lập với mọi ví dụ ở trên. Tất cả thuộc company code V300, năm 2026, cùng VND. Không có số dư đầu kỳ, thuế, ngoại tệ, chi phí giao hàng, xuất kho, thanh toán, clearing hoặc reversal. Mỗi dòng là một hóa đơn gốc khác nhau; không cộng chứng từ MM và FI của cùng dòng thành hai hóa đơn.

| Mã hồ sơ | Thông tin đã xác minh |
|---|---|
| A | Invoice tiện ích A-1201, 2.000.000. Tạo bằng nghiệp vụ FI trực tiếp. FI V300/1900030001/2026 posted: Nợ chi phí 2.000.000, Có supplier 2.000.000. |
| B | Invoice B-1202 cho PO stock 4500031000/item 10, 10 EA × 600.000 = 6.000.000. GR đủ 10 EA có định giá đã post: Nợ tồn kho 6.000.000, Có GR/IR 6.000.000. MM invoice 5100031000/2026 posted, có PO/item reference; FI V300/5100030002/2026 posted: Nợ GR/IR 6.000.000, Có supplier 6.000.000. Invoice bị payment block. |
| C | Invoice C-1203, 1.000.000. Nguồn LIV được xác nhận, không PO; nhập dòng G/L trực tiếp. MM invoice 5100032000/2026 và FI V300/5100030003/2026 đều posted. FI: Nợ chi phí 1.000.000, Có supplier 1.000.000. |
| D | Invoice D-1204, 1.500.000. PO tiêu dùng có account assignment và non-valuated GR hợp lệ đã được nhận. Invoice được post qua LIV, có PO/item reference. FI V300/5100030004/2026 posted: Nợ chi phí 1.500.000, Có supplier 1.500.000. |
| E | Invoice E-1205 cho một PO stock riêng, 2.400.000. GR có định giá đã post: Nợ tồn kho 2.400.000, Có GR/IR 2.400.000. MM invoice và FI liên quan đang parked, chưa có actual IR posted. |
| F | Invoice F-1206, 700.000. Tạo bằng nghiệp vụ FI trực tiếp; FI V300/1900030006/2026 posted: Nợ chi phí 700.000, Có supplier 700.000. Header text có chuỗi “PO 4500039999”. Đã xác nhận chuỗi này chỉ là text, không có invoice MM hay phân bổ LIV của hồ sơ F. |

Yêu cầu:

1. Phân loại nguồn và tham chiếu của từng hồ sơ A–F.
2. Vì sao C không được xếp FI trực tiếp chỉ vì không có PO?
3. Vì sao D không được xếp FI trực tiếp chỉ vì Nợ chi phí?
4. Vì sao F không trở thành MM có PO chỉ vì header text?
5. Tính phần tăng tồn kho, chi phí, GR/IR và công nợ supplier actual từ toàn bộ hồ sơ, theo giả định của bài.
6. Payment block của B có làm loại 6.000.000 khỏi công nợ actual không?
7. Nếu chỉ nhìn danh sách invoice và FI numbers, điều gì khiến có thể đếm trùng B hoặc tính nhầm E?
8. Với E, cần kiểm tra gì trước khi post tiếp để không nhập lại hóa đơn gốc?

### 11.2. Phần tự đối chiếu

**Phân loại nguồn và tham chiếu:**

| Hồ sơ | Nguồn | Tham chiếu | Trạng thái actual invoice |
|---|---|---|---|
| A | FI trực tiếp | Không có LIV PO reference trong ca | Posted |
| B | MM/LIV | Có PO stock/item | Posted, payment blocked |
| C | MM/LIV | Không PO, dòng G/L trực tiếp | Posted |
| D | MM/LIV | Có PO tiêu dùng/item | Posted |
| E | MM/LIV | Có PO stock riêng | Invoice parked; GR đã posted |
| F | FI trực tiếp | Chỉ có số PO trong text theo dữ kiện | Posted |

**Câu 2–4.** C có nguồn LIV và MM invoice được xác nhận; non-PO không biến nó thành FI trực tiếp. D có nguồn LIV và PO reference, còn Nợ chi phí là phù hợp với nhánh account-assigned/non-valuated GR đã cho. F được xác nhận là FI trực tiếp; text không tạo quan hệ invoice verification.

**Câu 5.** Chỉ cộng các ảnh hưởng actual đã post:

| Chỉ tiêu | Phép tính | Kết quả |
|---|---|---:|
| Tồn kho | GR của B 6.000.000 + GR của E 2.400.000 | Nợ 8.400.000 |
| Chi phí | A 2.000.000 + C 1.000.000 + D 1.500.000 + F 700.000 | Nợ 5.200.000 |
| GR/IR | Có B 6.000.000 − Nợ IR-B 6.000.000 + Có E 2.400.000 | Có 2.400.000 |
| Supplier | A 2.000.000 + B 6.000.000 + C 1.000.000 + D 1.500.000 + F 700.000 | Có 11.200.000 |

Kiểm tra cân của phạm vi bài: tổng Nợ 8.400.000 + 5.200.000 = 13.600.000; tổng Có 2.400.000 + 11.200.000 = 13.600.000. Phép kiểm tra này xác nhận số học của tập dữ kiện, không thay thế việc phân loại nguồn và kiểm tra tài khoản.

E chưa có IR actual, nên không cộng 2.400.000 của parked invoice vào supplier posted. Với D, GR không định giá không đóng góp thêm actual expense; chi phí 1.500.000 đã được tính một lần tại IR.

**Câu 6.** Không loại B khỏi công nợ actual. Invoice và FI đã posted; payment block ảnh hưởng bước thanh toán, không tự đảo khoản phải trả.

**Câu 7.** MM invoice của B và FI follow-on là hai đối tượng liên quan của cùng một invoice, nên không cộng cả hai như hai công nợ. E có số MM/FI parked nhưng chưa có IR actual; phải lọc trạng thái chứ không đếm mọi số xuất hiện.

**Câu 8.** Với E, mở parked invoice hiện hữu, kiểm tra supplier/reference/amount/PO item, trạng thái workflow và FI liên quan, rồi xử lý tiếp đúng đối tượng theo quy trình. Đồng thời kiểm tra không có invoice posted khác cho cùng hóa đơn gốc. Không tạo một invoice mới chỉ vì parked invoice chưa xuất hiện trong danh sách supplier posted.

### 11.3. Câu hỏi vận dụng

Một đồng nghiệp nói: “Hóa đơn B bị chặn; cứ nhập FB60 để trả cho supplier trước, sau đó xử lý PO sau.” Hãy viết phản hồi nghiệp vụ trong ba câu.

Gợi ý tự đối chiếu:

> Invoice B đã post và đã ghi công nợ 6.000.000; payment block không có nghĩa thiếu FI. Nhập lại cùng hóa đơn qua FI trực tiếp có thể tạo công nợ trùng và không xử lý nguyên nhân chặn của invoice mua hàng. Cần kiểm tra lý do block và chứng từ hiện hữu theo quy trình giải quyết variance/thanh toán được cấp quyền.

Câu trả lời tốt giữ nguyên hai mục tiêu: không bỏ sót nghĩa vụ phải trả và không tạo thêm một bản ghi công nợ để vượt qua kiểm soát của invoice đã có.

## 12. Tự kiểm tra trước khi chốt kết luận

- Đã xác nhận nguồn là FI trực tiếp hay MM/LIV, không chỉ nhìn tên màn hình.
- Đã tách việc có PO reference khỏi việc có số PO trong text.
- Đã kiểm tra supplier, company code, invoice reference và số tiền để nhận diện hóa đơn gốc.
- Đã dùng đủ khóa FI và invoice MM, đúng năm và đúng môi trường.
- Đã đọc trạng thái posted/parked/reversed cùng trạng thái payment block riêng.
- Đã mở đúng PO item và GR/nhận dịch vụ khi quy trình yêu cầu.
- Đã giải thích đối ứng chi phí, tồn kho hoặc GR/IR theo điều kiện của nhánh.
- Đã tránh cộng trùng invoice MM và FI follow-on.
- Đã kiểm tra chứng từ hiện hữu trước khi đề xuất nhập mới hoặc điều chỉnh.
- Đã nêu rõ mốc chốt, tiền tệ và giới hạn bằng chứng.

Khi trình bày kết quả, nêu được một chuỗi rõ ràng: **hóa đơn gốc → nguồn xử lý → tham chiếu nghiệp vụ → FI posted → trạng thái công nợ**. Chuỗi này giúp kế toán và mua hàng cùng xác định đúng việc cần xử lý, ngay cả khi cả hai loại hóa đơn đều đang xuất hiện trong danh sách khoản phải trả.
