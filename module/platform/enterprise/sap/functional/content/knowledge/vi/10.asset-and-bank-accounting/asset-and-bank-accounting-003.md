# Kiểm chứng mua tài sản qua FI hoặc tích hợp từ MM

Một máy đã nhận về chưa chắc đã được ghi tăng trên SAP; ngược lại, tài sản có giá trị trên sổ không chứng minh hóa đơn nhà cung cấp đã được thanh toán. Khi mua tài sản qua FI hoặc MM, cần kiểm tra đúng sự kiện làm phát sinh nguyên giá, chứng từ phải trả và tài khoản trung gian.

Bài học thuộc module SAP_FUNCTIONAL, tập trung vào đối chiếu dữ liệu chủ, chứng từ mua hàng và bút toán giữa FI-AA, FI-AP, MM và G/L. Mục tiêu là giải thích được vì sao cùng một tài sản có thể tăng giá trị tại thời điểm khác nhau theo luồng đã thiết kế, đồng thời phát hiện thiếu ghi nhận hoặc vốn hóa hai lần.

Các mã và số tiền dưới đây là **dữ liệu giả định phục vụ học tập**. Bài không công bố một lần chạy SAP thực tế. Mọi quyết định vốn hóa, thuế và ngày ghi nhận phải theo chính sách và quy trình được phê duyệt cho doanh nghiệp.

Sau bài học, người học cần:

- Phân biệt mua tài sản tích hợp công nợ qua FI, mua qua MM và acquisition không tích hợp AP.
- Kiểm tra account assignment trên PO và thời điểm ghi tăng tài sản ở valuated/non-valuated goods receipt.
- Nối được asset, chứng từ nguồn, accounting document và dòng nhà cung cấp.
- Đối chiếu APC, GR/IR, tài khoản kỹ thuật và phải trả theo đúng phạm vi.
- Giải thích chênh lệch invoice, ngày giá trị, payment block và sai lệch do xử lý nguồn.

## 1. Phân biệt các luồng trước khi lập kỳ vọng

| Luồng | Nguồn thao tác chính | Thời điểm cần kiểm tra acquisition | Khoản phải trả nhà cung cấp |
|---|---|---|---|
| FI tích hợp AP, không PO | Nghiệp vụ invoice mua tài sản có gán asset | Khi nghiệp vụ tích hợp được ghi sổ | Phát sinh trong cùng nghiệp vụ, dù có thể có nhiều phần/chứng từ |
| FI không tích hợp AP | Acquisition vào asset qua tài khoản đối ứng; invoice AP được nhập riêng | Khi bước FI-AA được ghi sổ | Phải kiểm tra bước AP riêng |
| MM với valuated GR | PO gán asset; GR có định giá; IR | Acquisition tại GR; IR có thể điều chỉnh giá trị | Invoice receipt ghi nhận phải trả |
| MM với non-valuated GR | PO gán asset; GR không định giá; IR | GR chưa ghi giá trị FI-AA; acquisition tại IR | Invoice receipt ghi nhận phải trả |

SAP mô tả nhiều cách external acquisition, gồm supplier invoicing tích hợp AP, quy trình đầu tư/AuC và luồng hai bước qua clearing. Vì vậy tên “mua qua FI” chưa đủ để dự đoán có supplier line hay không. [SAP Help – External Asset Acquisitions](https://help.sap.com/docs/SAP_S4HANA_CLOUD/3e5fcf2c768746049b5627bd5a42f720/3cf74e52ecbacc71e10000000a44176d.html)

Trong MM thông thường của bài, asset được gán trên PO qua account assignment category **A**. Thiết lập Non-Valuated Goods Receipt là điểm điều khiển quan trọng phải đọc trực tiếp, không suy ra từ tên PO hoặc màn hình nhận hàng. [SAP Learning – Procurement of Fixed Assets with Valuated Goods Receipt](https://learning.sap.com/courses/asset-accounting-integration-aspects/executing-the-procurement-of-fixed-asset-process-for-valuated-goods-valuated-goods_fb1f621d-4b67-4de2-9ff3-1e0e64c3b703)

Bài không dùng kiến trúc Central Finance hoặc luồng đặc thù ngành. Không lấy hướng dẫn account assignment của Central Asset Acquisition Integration thay cho luồng PO asset trực tiếp đang xét.

## 2. Những sự kiện không được coi là tương đương

| Sự kiện | Điều nó chứng minh | Điều chưa chứng minh |
|---|---|---|
| Tạo asset master | Có hồ sơ nhận diện và dữ liệu điều khiển tài sản | Đã có APC hoặc supplier invoice |
| Duyệt PO | Có đơn mua được chấp thuận theo quy trình | Đã nhận hàng, vốn hóa hoặc ghi phải trả invoice |
| Post GR | Có ghi nhận nhận hàng theo nguồn | Mọi GR đều tạo giá trị tài sản |
| Hold/park invoice | Dữ liệu được lưu ở một trạng thái trung gian | Đã posted vào FI/AP/AA |
| Post invoice | Có ghi sổ theo nguồn, nếu thành công | Đã thanh toán |
| Payment block | Có kiểm soát giữ thanh toán theo phạm vi | Acquisition đã bị đảo hoặc APC bằng 0 |
| Payment | Nghĩa vụ được xử lý thanh toán theo chứng từ | Tự tạo acquisition mới hoặc thay thế đối chiếu nguồn mua |
| Planned depreciation | Có giá trị khấu hao dự kiến | Depreciation đã được ghi sổ G/L |

Trước khi kiểm chứng, ghi đúng trạng thái. “Đã lưu” và “đã có số” là mô tả chưa đủ rõ: số có thể là số PO, logistics invoice hoặc accounting document khác nhau.

## 3. Bộ dữ liệu giả định và quy tắc tách nhánh

Dùng cùng điều kiện kinh tế để so các luồng, nhưng mỗi nhánh phải có dữ liệu thử riêng hoặc được đặt lại đúng cách. Không nhập cả FI lẫn MM cho cùng một nghĩa vụ rồi cộng chúng.

| Thuộc tính | Dữ liệu học tập |
|---|---|
| Company code | AC03 |
| Nhà cung cấp | SUP-AS03 |
| Tài sản | Máy kiểm tra A |
| Asset class/account determination | Class máy móc và khóa tương ứng đã được xác nhận trong sandbox |
| Asset number | Số main/sub thực tế do môi trường cấp, lưu riêng mỗi nhánh |
| Đối tượng chi phí | CC-TEST |
| Tiền tệ chứng từ và công ty | VND |
| Số lượng | 1 máy |
| Giá mua cơ sở | 120.000.000 VND |
| Ngày PO cho nhánh MM | 01/07/2026 |
| Ngày nhận hàng dự kiến/thực tế của ca | 05/07/2026 |
| Ngày invoice và posting trong ca cơ sở | 10/07/2026 |
| Giá invoice cơ sở | 120.000.000 VND |
| Phạm vi định giá chính | Một phạm vi đã được xác nhận; gọi là LOCAL trong bài |
| Yếu tố lược bỏ | Thuế, chiết khấu, ngoại tệ, phí, giá trị còn lại và các điều chỉnh khác bằng 0 hoặc không phát sinh |

Các ký hiệu tài khoản:

| Vai trò | Ký hiệu dùng trong bài |
|---|---|
| Nguyên giá máy | TS-MAY |
| Phải trả supplier | SUP-AS03 qua tài khoản đối chiếu AP |
| GR/IR | GRIR |
| Technical clearing của integrated asset acquisition nếu áp dụng | KT-TS |
| Clearing của quy trình FI hai bước | CL-TS |

Đây là vai trò học tập, không phải số G/L nhập trực tiếp. KT-TS, GRIR và CL-TS có mục tiêu khác nhau; không mặc định chúng là một tài khoản.

Các nhánh:

- **A:** FI tích hợp AP, không PO, invoice 120 triệu.
- **B:** MM valuated GR, invoice bằng PO 120 triệu.
- **B2:** Biến thể độc lập của B, invoice 126 triệu; chỉ xét chênh 6 triệu được phép vốn hóa theo dữ kiện.
- **C:** MM non-valuated GR, invoice 120 triệu.
- **D:** FI hai bước không tích hợp AP, dùng để nhận diện acquisition và phải trả được ghi riêng.

Không cộng APC của A, B, B2, C và D thành số mua nhiều máy. Chúng là phép đối chứng cho cùng một tình huống kinh tế trên các bộ dữ liệu riêng.

## 4. Chuẩn bị dữ liệu chủ và cấu hình cần đọc

### 4.1. Asset master

Kiểm tra đúng company code, asset class, account determination, số main/sub, mô tả, cost center/time interval và dữ liệu định giá. Asset phải sẵn sàng nhận acquisition theo quy trình.

Asset class nối dữ liệu asset với tập G/L qua account determination; depreciation terms và account assignment trên asset vẫn cần kiểm tra riêng. Chọn đúng class không tự đảm bảo useful life hoặc cost center đúng. [SAP Learning – Explaining the Components of an Asset Class](https://learning.sap.com/courses/configuring-asset-accounting-in-sap-s4hana/explaining-the-components-of-an-asset-class)

Lưu số tài sản trong phiếu kiểm chứng. Không xác định chỉ bằng description “Máy kiểm tra A”, vì mỗi nhánh thử có thể có mô tả giống nhau.

### 4.2. Supplier và G/L

Supplier phải có dữ liệu kế toán phù hợp company code, đúng nhận diện và điều kiện ghi nhận. G/L được mapping cho APC, clearing và các vai trò liên quan phải tồn tại, có thuộc tính phù hợp.

Tài khoản đối chiếu tài sản được cập nhật qua nghiệp vụ asset; không dùng bút toán trực tiếp vào reconciliation account để thay cho acquisition. SAP Learning phân biệt tài khoản tài sản và technical clearing trong luồng integrated. [SAP Learning – Posting Acquisitions for Fixed Assets](https://learning.sap.com/courses/asset-accounting-processes/posting-acquisitions-for-fixed-assets_f46e3701-cae3-4f11-b63c-deb74d1dd2f5)

Nếu một bên lỗi dữ liệu chủ, ghi sai lệch. Không đổi loại tài khoản hoặc bỏ trường bắt buộc chỉ để một test có thể post.

### 4.3. Phạm vi định giá và phiên bản

Ghi edition/release, mô hình Asset Accounting, ledger/accounting principle và depreciation area/valuation view đang xem. LOCAL là nhãn nghiệp vụ; không tự suy mã area 01 luôn có nghĩa LOCAL trong mọi hệ thống.

Các mô hình có Universal Parallel Accounting có cấu trúc và logic ghi sổ khác với mô hình FI-AA trước đó. Do đó bảng bút toán trong bài mô tả tác động kinh tế hoặc một cách triển khai đã nêu, không bắt mọi release phải có cùng số chứng từ. [SAP Help – Universal Parallel Accounting](https://help.sap.com/docs/SAP_S4HANA_ON-PREMISE_UPA/e55549ee96814207af9232a7688dd64a/9dcffed7a95741f9abe0db8bfd8a7f81.html?locale=en-US&state=PRODUCTION&version=2025.1_UPA)

## 5. Nhánh A — mua qua FI tích hợp với công nợ nhà cung cấp

### 5.1. Xác nhận đang dùng luồng integrated

Mục tiêu là nhập nghiệp vụ mua asset không tham chiếu PO nhưng tích hợp AP: khi post thành công, phải thấy cả acquisition và nghĩa vụ supplier theo thiết kế.

Trong Public Edition được tài liệu dẫn, Manage Supplier Invoices (F0859), mở từ tile Create Supplier Invoice, hỗ trợ acquisition tích hợp AP không PO khi integration được cấu hình phù hợp. Tài liệu nêu activity Activate Direct Posting to G/L & Material Accounts & Assets (106330). [SAP Help – Post Acquisition Integrated Using Manage Supplier Invoices](https://help.sap.com/docs/SAP_S4HANA_CLOUD/3e5fcf2c768746049b5627bd5a42f720/c96421d8497b4df782ee75b7ee81fef4.html?locale=en-US&q=budget+quantity&state=PRODUCTION&version=2608.500)

Không suy rằng mọi app tên “Post Asset Acquisition” đều tạo supplier line. Cần đọc chức năng đang dùng trước khi nhập.

### 5.2. Đối chiếu đầu vào

| Nhóm dữ liệu | Kỳ vọng A |
|---|---|
| Company code/tiền tệ | AC03/VND |
| Supplier | SUP-AS03 |
| Invoice reference | Mã invoice thử của nhánh A |
| Asset account assignment | Đúng asset main/sub của A |
| Số tiền vốn hóa | 120.000.000 |
| Phải trả | 120.000.000 |
| Ngày | Đúng document/posting/asset value date đã xác nhận |
| Phạm vi định giá | Đúng LOCAL và phạm vi ledger được phép |

Xem simulation/preview nếu chức năng có hỗ trợ. Đọc account type và nhận diện asset, không chỉ nhìn description ở dòng chi phí. Nếu chọn G/L expense thông thường thay asset account assignment, invoice có thể tạo phải trả nhưng không tạo APC như mục tiêu.

### 5.3. Kỳ vọng tác động thuần

| Đối tượng | Nợ (VND) | Có (VND) |
|---|---:|---:|
| TS-MAY/asset | 120.000.000 | 0 |
| SUP-AS03/phải trả | 0 | 120.000.000 |

Bảng là ảnh hưởng thuần theo phạm vi đang xem. Trong một số mô hình integrated, hệ thống tạo phần operational và phần valuating qua KT-TS. Phải mở đủ các chứng từ/ledger liên quan trước khi kết luận.

Ví dụ minh họa khi có technical clearing:

| Phần xử lý | Nợ | Có |
|---|---|---|
| Operational invoice | KT-TS 120.000.000 | Supplier 120.000.000 |
| Valuating asset | TS-MAY 120.000.000 | KT-TS 120.000.000 |

Các tài liệu SAP mô tả cách tách và đối ứng này trong integrated acquisition. Tài khoản kỹ thuật phải được kiểm tra trong đúng phạm vi định giá; không chọn một dòng operational rồi kết luận asset đã bị hạch toán vào tài khoản trung gian mãi mãi. [SAP Help – Example 1: Acquisition, Integrated Posting](https://help.sap.com/docs/SAP_S4HANA_ON-PREMISE/67e323b7117e4c91869c258933f47182/fbd754c48e444954bdddd671695a9939.html)

### 5.4. Kết quả cần đọc sau post

- Asset A tăng APC 120.000.000 trong LOCAL theo dữ liệu ca.
- G/L nguyên giá thực tế đúng mapping TS-MAY.
- Supplier có phải trả 120.000.000, trạng thái open nếu chưa thanh toán/clearing.
- Mối liên hệ invoice–journal entry–asset được truy vết.
- Không có acquisition độc lập thứ hai cho cùng invoice.
- Các tài khoản kỹ thuật liên quan được giải thích đầy đủ.

Một invoice chưa thanh toán vẫn có thể vốn hóa đúng. Không chờ payment để ghi nhận rằng acquisition đã hoàn tất nếu luồng hợp lệ đã post ở invoice.

## 6. Nhánh B — mua qua MM với valuated goods receipt

### 6.1. Kiểm tra PO và account assignment

PO nhánh B có 1 máy, giá 120.000.000, đúng supplier/company code và gán đúng asset main/sub của B.

| Trường/đối tượng | Điều phải xác nhận |
|---|---|
| Account assignment category | Asset (A) trong luồng MM của bài |
| Asset main/sub | Thuộc đúng AC03 và đúng máy của nhánh B |
| Quantity/unit/price | 1 máy; giá trị PO 120.000.000 |
| Non-Valuated Goods Receipt | Không được chọn trong nhánh B |
| GR/IR controls | Phù hợp thiết kế nhận hàng và invoice |
| Trạng thái phê duyệt | Đủ điều kiện thực hiện theo quy trình |

Không chỉ kiểm tra tài khoản G/L ở PO rồi bỏ asset number. Một dòng gán nhầm asset vẫn có thể dùng cùng G/L nguyên giá và số tiền đúng, nhưng hồ sơ máy nhận giá trị sai.

### 6.2. Tại GR ngày 05/07

Với valuated GR của luồng SAP được mô tả, nhận hàng tạo accounting document và capitalizes asset; giá trị ban đầu theo PO. [SAP Learning – Procurement of Fixed Assets with Valuated Goods Receipt](https://learning.sap.com/courses/asset-accounting-integration-aspects/executing-the-procurement-of-fixed-asset-process-for-valuated-goods-valuated-goods_fb1f621d-4b67-4de2-9ff3-1e0e64c3b703)

Tác động kinh tế giản lược:

| Đối tượng | Nợ (VND) | Có (VND) |
|---|---:|---:|
| TS-MAY/asset B | 120.000.000 | 0 |
| GRIR | 0 | 120.000.000 |

Kết quả tại mốc chỉ có GR:

- Đã nhận 1 máy theo chứng từ logistics.
- APC tăng 120.000.000.
- Có bút toán liên quan GR/IR 120.000.000.
- Chưa có supplier invoice của nhánh B nếu IR chưa được post.
- Chưa có khoản thanh toán.

“Supplier open item bằng 0” tại mốc này không chứng minh không có ảnh hưởng nghĩa vụ/bút toán bên Có: ca đang có GR/IR. Cần đọc đúng đối tượng thay vì tìm mọi số phải trả chỉ trong supplier line items.

### 6.3. Tại IR ngày 10/07, invoice bằng PO

Tác động giản lược:

| Đối tượng | Nợ (VND) | Có (VND) |
|---|---:|---:|
| GRIR | 120.000.000 | 0 |
| SUP-AS03/phải trả | 0 | 120.000.000 |

Tại kết thúc ca cơ sở B:

| Chỉ tiêu | Kỳ vọng |
|---|---:|
| APC của máy | 120.000.000 |
| Giá trị supplier invoice | 120.000.000 |
| GR/IR thuần của đúng PO item khi đã khớp đầy đủ | 0 |
| Phải trả chưa thanh toán | 120.000.000 |
| APC tăng thêm vì invoice không chênh | 0 |

Không ghi acquisition FI riêng 120.000.000 sau invoice. Tài sản đã tăng ở GR; làm lại sẽ tạo nguy cơ vốn hóa hai lần.

“GR/IR thuần bằng 0” trong bảng là đối chiếu số tiền/PO item của ca đã đầy đủ; không đồng nghĩa mọi dòng tài khoản GR/IR toàn công ty đều được clearing hoặc không có nghiệp vụ khác.

## 7. Nhánh B2 — invoice cao hơn giá trị đã ghi tại GR

B2 là biến thể độc lập của B. Giữ PO/GR 120.000.000 nhưng invoice là **126.000.000 VND**. Dữ kiện giả định chênh 6.000.000 đã được xác minh và được phép tính vào APC trong cùng năm, không có thuế hoặc yếu tố khác.

### 7.1. Tính chênh trước khi kiểm tra SAP

**126.000.000 − 120.000.000 = 6.000.000 VND**.

Trong luồng mua asset với valuated GR, SAP mô tả giá trị APC được điều chỉnh khi invoice khác giá trị đã ghi ở GR. Cách phân loại nghiệp vụ có thể còn phụ thuộc acquisition/credit memo và năm của giao dịch. [SAP Help – Goods Receipt and Invoice Receipt with Reference to Asset](https://help.sap.com/docs/SAP_ERP/b350210eef6443b6bb3a155840ff905c/113fde531ed3424de10000000a174cb4.html?q=Deriving+the+Functional+Area)

Tác động tổng quát kỳ vọng tại IR của B2:

| Đối tượng | Nợ (VND) | Có (VND) |
|---|---:|---:|
| GRIR theo giá trị đã ghi ở GR | 120.000.000 | 0 |
| Asset — phần điều chỉnh APC | 6.000.000 | 0 |
| SUP-AS03/phải trả | 0 | 126.000.000 |

Cấu trúc chứng từ thực tế có thể có thêm phần kỹ thuật theo mô hình; bảng giải thích số tiền cần đối chiếu, không bắt mọi giao diện hiển thị một journal entry ba dòng.

### 7.2. Kết quả cuối cùng của riêng B2

| Chỉ tiêu | Sau GR | Sau IR |
|---|---:|---:|
| APC | 120.000.000 | 126.000.000 |
| Phải trả supplier invoice | Chưa có invoice | 126.000.000 |
| GR/IR thuần của ca | Có 120.000.000 | 0 |
| Giá trị tăng tại IR | Chưa có | 6.000.000 |

Sai lệch cần phát hiện:

- APC 120.000.000: có thể thiếu phần điều chỉnh hoặc đang đọc sai phạm vi.
- APC 246.000.000: có thể đã cộng nguyên invoice 126.000.000 lần nữa vào APC sau GR.
- Supplier 120.000.000: chưa khớp invoice 126.000.000 của biến thể.
- Chênh 6.000.000 đi vào tài khoản khác: cần kiểm tra thiết kế và bản chất, không tự gọi là đúng acquisition của B2.

Không áp dụng kết quả B2 cho chi phí không được vốn hóa hoặc invoice khác năm mà chưa phân tích. Phép tính 6 triệu không tự quyết định chính sách kế toán.

### 7.3. Tolerance và payment block là kiểm soát riêng

Nếu giá vượt dung sai, hệ thống có thể giữ hoặc chặn thanh toán theo luồng và cấu hình. Một invoice đã posted nhưng payment blocked khác với một invoice chưa posted.

Create Supplier Invoice – Advanced có phân biệt trạng thái hold/park/post và có thể post invoice nhưng chặn thanh toán khi vượt dung sai. Vì vậy phải đọc cả trạng thái chứng từ, asset values và payment block. [SAP Help – Create Supplier Invoice – Advanced](https://help.sap.com/docs/SAP_S4HANA_CLOUD/0e602d466b99490187fcbb30d1dc897c/f9467657a11a0522e10000000a44147b.html?version=LATEST)

Nếu B2 được post hợp lệ nhưng bị giữ thanh toán, không suy APC phải quay về 0. Nếu invoice mới là draft, không ghi kết quả supplier liability/adjustment như đã posted.

## 8. Nhánh C — MM với non-valuated goods receipt

Đặt lại dữ liệu hoặc dùng bộ dữ liệu C riêng. PO vẫn 1 máy 120.000.000, nhưng **Non-Valuated Goods Receipt được chọn** theo thiết kế.

### 8.1. Tại GR ngày 05/07

SAP mô tả non-valuated GR của luồng này không tạo Financial Accounting document và chưa capitalizes asset. Acquisition được ghi khi invoice receipt. [SAP Learning – Procurement of Fixed Assets with Non-Valuated Goods Receipt](https://learning.sap.com/courses/asset-accounting-integration-aspects/executing-the-procurement-of-fixed-asset-process-for-non-valuated-goods_e2eee1ef-63be-42e7-9ff2-5717603d9236)

Kết quả kỳ vọng của C tại GR:

| Tiêu chí | Kỳ vọng |
|---|---|
| Nhận hàng logistics | Có chứng từ nhận 1 máy |
| PO history | Có dấu vết GR phù hợp |
| Accounting document từ riêng non-valuated GR | Không có trong luồng ca |
| APC tăng do GR | 0 |
| Supplier invoice | Chưa có nếu IR chưa post |

Không kết luận “tích hợp hỏng” chỉ vì sau GR APC vẫn 0. Trước hết đọc thiết lập non-valuated và xác định người kiểm tra đang áp kỳ vọng của nhánh B lên nhánh C hay không.

Ngược lại, có chứng từ nhận hàng không chứng minh đã hoàn tất yêu cầu kế toán cuối kỳ. Nhánh này cần theo dõi các asset đã nhận nhưng chưa có invoice để xử lý theo quy trình đóng kỳ và chính sách áp dụng.

### 8.2. Tại IR ngày 10/07

Khi IR 120.000.000 được post đúng trong luồng C, asset được vốn hóa theo invoice. Tác động thuần giản lược:

| Đối tượng | Nợ (VND) | Có (VND) |
|---|---:|---:|
| TS-MAY/asset C | 120.000.000 | 0 |
| SUP-AS03/phải trả | 0 | 120.000.000 |

Các phần kỹ thuật và số chứng từ cần được đọc theo mô hình. Không bắt buộc phải có cùng cặp bút toán GRIR như nhánh B khi C không ghi giá trị tại GR.

### 8.3. Kiểm tra asset number tại thời điểm IR

Trong luồng non-valuated được SAP mô tả, asset được gán có thể được điều chỉnh ở bước invoice theo khả năng quy trình. Do đó phải đọc asset thực tế nhận APC sau IR, không chỉ lưu ảnh asset number ban đầu trên PO. [SAP Learning – Procurement of Fixed Assets with Non-Valuated Goods Receipt](https://learning.sap.com/courses/asset-accounting-integration-aspects/executing-the-procurement-of-fixed-asset-process-for-non-valuated-goods_e2eee1ef-63be-42e7-9ff2-5717603d9236)

Nếu PO dự kiến asset C nhưng invoice ghi vào asset khác, kiểm tra căn cứ thay đổi. Cùng company code/class/G/L không làm hai asset trở thành một đối tượng.

Ca C yêu cầu đúng máy và đúng hồ sơ được duyệt. Không thay asset chỉ để vượt thông báo master chưa đầy đủ.

## 9. Nhánh D — FI acquisition không tích hợp AP

Dùng nhánh này để nhận biết một lỗi kiểm chứng phổ biến: thấy APC tăng rồi cho rằng supplier invoice chắc chắn đã có.

### 9.1. Hai bước khác nhau

Trong mô hình hai bước của ca D:

| Bước | Nợ | Có |
|---|---|---|
| Invoice AP | CL-TS 120.000.000 | SUP-AS03 120.000.000 |
| Acquisition FI-AA | TS-MAY 120.000.000 | CL-TS 120.000.000 |

Sau cả hai bước hợp lệ, APC là 120.000.000, phải trả 120.000.000 và clearing của đúng cặp nghiệp vụ có số dư thuần 0.

Nếu mới thực hiện bước acquisition, có APC nhưng chưa thể suy invoice supplier đã được ghi. Nếu mới nhập invoice AP, có phải trả và clearing nhưng chưa có APC của máy theo ca.

### 9.2. Phạm vi của app acquisition riêng

Trong Public Edition theo tài liệu dẫn, Post Asset Acquisition – And Quantity Adjustment (F6488) ghi acquisition không PO và không tích hợp AP; dùng tài khoản đối ứng thay vì tự tạo supplier liability. Ứng dụng có chức năng simulation và chỉ post cho asset đã tồn tại. [SAP Help – Post Asset Acquisition – And Quantity Adjustment](https://help.sap.com/docs/SAP_S4HANA_CLOUD/3e5fcf2c768746049b5627bd5a42f720/95632dce3f2d4b25b677eefb34603ef2.html)

Không dùng việc cùng tên “acquisition” để chọn F6488 thay luồng integrated rồi bỏ qua invoice AP. Tên ứng dụng cần được nối với tính năng thực tế.

### 9.3. Zero balance khác open-item clearing

Trong luồng F6488 hai bước của Public Edition hiện được SAP mô tả, clearing account phải không quản lý open item; sau hai bút toán đúng, tài khoản cân về 0 nhưng không có cùng cơ chế clearing hai open item như một số luồng FI truyền thống. [SAP Help – External Asset Acquisitions](https://help.sap.com/docs/SAP_S4HANA_CLOUD/3e5fcf2c768746049b5627bd5a42f720/3cf74e52ecbacc71e10000000a44176d.html)

Vì vậy cần ghi rõ app/mô hình trước khi đặt tiêu chí “phải có clearing document” cho CL-TS. Không áp yêu cầu của một giao dịch FI khác lên luồng không hỗ trợ.

Ngay cả số dư 0 cũng cần đối chiếu tham chiếu: một invoice A có thể bị bù với acquisition B sai nguồn. Tổng bằng 0 không chứng minh đúng từng máy.

## 10. Các ngày phải đọc ở cả chứng từ nguồn lẫn asset

### 10.1. Sự kiện post khác ngày lưu trên master

Thời điểm hệ thống tạo acquisition là một câu hỏi; asset value date và capitalization/depreciation start được ghi trong dữ liệu là các câu hỏi liên quan nhưng khác.

Ví dụ, ở non-valuated GR, lúc GR chưa có capitalization posting, nhưng khi IR được ghi, hệ thống có thể xác định các ngày dựa vào nguồn và logic áp dụng. Không suy ngược rằng mọi ngày phải bằng IR posting date chỉ vì giá trị được tạo tại IR.

SAP mô tả asset value date, các mặc định theo nguồn và period control ảnh hưởng kỳ khấu hao. Phải đọc giá trị thực tế thay vì dùng duy nhất ngày nhập invoice. [SAP Help – Dates in Asset Accounting](https://help.sap.com/docs/SAP_S4HANA_CLOUD/3e5fcf2c768746049b5627bd5a42f720/9736dd51e2193946e10000000a44538d.html)

### 10.2. Phiếu đối chiếu ngày

| Loại ngày | Bằng chứng |
|---|---|
| PO date | Đơn mua được tạo/duyệt khi nào |
| Receipt date/posting date | Nhận hàng thực tế và ngày ghi sổ GR |
| Invoice/document date | Ngày hóa đơn supplier |
| IR posting date | Kỳ ghi nhận invoice |
| Asset value date | Ngày giá trị của từng nghiệp vụ asset liên quan |
| Capitalization date trên asset | Giá trị đã được lưu sau luồng |
| Depreciation start | Kết quả theo điều khoản/period control |
| Payment/clearing date | Thời điểm xử lý công nợ, không tự là ngày acquisition |

Nếu các ngày khác nhau, giải thích bằng nguồn và quy tắc. Không tự đổi asset value date để làm khấu hao theo một con số mong muốn khi chưa xác định vì sao khác.

### 10.3. Biến thể độc lập qua kỳ

Đặt một nhánh riêng: GR ngày 30/06/2026, IR ngày 05/07/2026; cùng giá 120.000.000. Không cộng vào ca tháng 07 trước đó.

| Mốc 30/06, chưa IR | Valuated GR | Non-valuated GR |
|---|---|---|
| Logistics receipt | Có | Có |
| Acquisition posting do GR | Có trong luồng được mô tả | Chưa có |
| APC do nghiệp vụ | 120.000.000 | 0 tại mốc trước IR |
| Supplier invoice | Chưa có | Chưa có |
| Theo dõi đóng kỳ | Đối chiếu asset và GR/IR | Xác định asset đã nhận/chưa invoice và xử lý theo chính sách |

Bảng phản ánh kết quả quy trình SAP theo thiết lập. Nó không kết luận yêu cầu báo cáo tài chính của doanh nghiệp đã được đáp ứng chỉ từ việc hệ thống chưa post. Bộ phận đóng kỳ phải đánh giá chứng từ và phương án điều chỉnh được duyệt nếu cần.

Không chạy acquisition FI riêng để “bù” cho non-valuated GR rồi để IR tháng sau tiếp tục vốn hóa cùng giá trị mà không có thiết kế xử lý. Đó là một con đường tạo ghi nhận trùng.

## 11. Đối chiếu từ nguồn tới sổ cái theo bốn hướng

### 11.1. Hướng logistics/mua hàng

Đọc PO item, account assignment, quantity/value, cờ valuated/non-valuated, lịch sử GR và IR. Chỉ một số PO không đủ: cần item và các chứng từ phát sinh.

Nếu asset được ghi nhận theo từng phần hoặc nhiều account assignment, phải chia kỳ vọng theo item/phân bổ thực tế. Ví dụ 1 máy của bài không chứng minh mọi PO nhiều asset có cùng bút toán.

### 11.2. Hướng Asset Accounting

Đọc đúng company code/main/sub, phạm vi định giá và fiscal year. Kiểm tra acquisition transaction, APC trước/sau và nguồn chứng từ.

Không so planned depreciation với giá trị acquisition đã post. Depreciation có thể được tính lại theo APC, ngày và điều khoản, nhưng không phải chứng từ supplier invoice.

### 11.3. Hướng supplier

Đọc invoice posted, số tiền, supplier reference, currency, payment block và open/cleared status. Supplier line item trả lời về công nợ; không thay cho toàn bộ giá trị tài sản hoặc GR/IR.

Nếu AP chưa có nhưng nhánh B đã có GR, có thể đúng ở mốc trước IR. Nếu nhánh A integrated đã post mà không thấy liability, cần kiểm tra app thật, trạng thái post và bộ lọc.

### 11.4. Hướng G/L

Đọc journal entry và dòng tài khoản theo đúng ledger, currency, period. Giải thích TS-MAY, GRIR, KT-TS và CL-TS đúng chức năng của chúng.

Manage Fixed Assets hỗ trợ xem dữ liệu master và các chỉ số như APC/accumulated depreciation/net book value, cùng drill-down phù hợp. Cần đối chiếu giá trị asset với journal entry thực tế. [SAP Help – Manage Fixed Assets](https://help.sap.com/docs/SAP_S4HANA_CLOUD/6b39bd1d0e5e4099a5b65d835c29c696/aec7ecb2ee11437bbbc2041572be9612.html?locale=ja-JP&state=PRODUCTION&version=2608.500)

Các số logistics, invoice và journal entry có thể khác nhau. Hồ sơ cần bảng liên kết, không yêu cầu mọi số phải giống nhau.

## 12. Phát hiện thiếu ghi nhận và vốn hóa trùng

| Biểu hiện | Khả năng cần kiểm tra |
|---|---|
| Nhánh B có GR, APC 120 triệu; IR 120 triệu nhưng APC thành 240 triệu | Có acquisition riêng thứ hai hoặc dữ liệu trùng ngoài luồng |
| Nhánh C có GR, APC 0 trước IR | Có thể đúng với non-valuated GR |
| Nhánh C sau IR posted vẫn APC 0 | Asset assignment, nguồn post, trạng thái, phạm vi định giá hoặc nghiệp vụ khác |
| FI acquisition có APC nhưng AP không có invoice | Có thể đã dùng luồng non-integrated mà bỏ bước AP |
| AP có invoice, clearing 120 triệu còn dư và asset chưa có giá trị | Thiếu bước FI-AA của luồng hai bước hoặc sai đối tượng |
| B2 APC chỉ 120 triệu sau invoice 126 | Thiếu/khác điều chỉnh hoặc đang đọc sai phạm vi |
| B2 APC 246 triệu | Có thể đã cộng toàn bộ invoice mới vào asset lần nữa |
| APC đúng nhưng asset khác nhận giá trị | Sai account assignment tại PO/IR hoặc thay đổi chưa được giải thích |
| Supplier liability đúng nhưng APC expense | Kiểm tra loại account assignment và tài khoản/nguyên tắc vốn hóa |
| Có cả FI invoice và MM invoice cho cùng nghĩa vụ | Rủi ro duplicate liability, dù mỗi luồng riêng có thể post thành công |

Kiểm soát trùng invoice khác với kiểm soát acquisition hai lần. Hệ thống có thể chặn một bản invoice trùng theo tiêu chí cấu hình nhưng không tự nhận mọi bút toán asset độc lập là cùng nghĩa vụ.

Trong SAP, logic duplicate invoice của FI và logistics invoice không hoàn toàn giống nhau. Khi thiết kế phép thử, ghi ứng dụng, loại nguồn, reference, supplier và trạng thái; không áp một bộ trường so khớp cho mọi luồng. [SAP KBA 3463526 – Duplicate invoice check in FI](https://userapps.support.sap.com/sap/support/knowledge/en/3463526), [SAP KBA 2646346 – Duplicate invoice check in F3041/MIRO](https://userapps.support.sap.com/sap/support/knowledge/en/2646346)

Để phát hiện vốn hóa trùng, đối chiếu cả PO/receipt/invoice với asset transactions và G/L. Không chỉ dựa vào việc không có cảnh báo duplicate.

## 13. Xử lý sai lệch theo đúng nguồn và trạng thái

Trước khi sửa, phân biệt lỗi dữ liệu chưa post với lỗi đã có accounting document.

### 13.1. Chứng từ chưa ghi sổ

Nếu PO gán sai asset hoặc invoice còn draft, xác định khả năng sửa trong nguồn và người có quyền. Lưu dữ liệu trước/sau, kiểm tra lại quantity/value, ngày và asset assignment.

Không ghi sổ một invoice sai chỉ để có chứng từ rồi sửa bằng bút toán bù. Khi bản nháp chưa có tác động kế toán, đó là cơ hội xác minh đầu vào đúng.

### 13.2. Chứng từ đã ghi sổ

Nếu nghiệp vụ sinh từ MM, cần xử lý theo chuỗi nguồn và điều kiện reversal/correction phù hợp. Không dùng journal entry G/L thông thường để bỏ qua PO history, invoice verification hoặc asset values.

SAP nêu Manage Journal Entries không cho reversal tùy ý các journal entry có nguồn ngoài FI; việc nút Reverse không dùng được có thể là hành vi theo nguồn chứng từ. [SAP KBA 2886994 – Reverse button greyed out](https://userapps.support.sap.com/sap/support/knowledge/en/2886994)

Trước khi chọn cách sửa, lưu:

- Asset/PO item/invoice và accounting document liên quan.
- APC, GR/IR, supplier balance trước sửa.
- Các giao dịch về sau như payment, depreciation hoặc điều chỉnh.
- Kỳ và ngày dự kiến của correction/reversal.
- Kết quả mong đợi sau toàn bộ chuỗi xử lý.

Nếu mục tiêu sửa invoice supplier bị sai, không mặc định phải đảo receipt logistics đúng. Nếu receipt thực sự sai, cũng không chỉ sửa công nợ rồi để lượng/PO history sai. Quyết định phải bám bản chất và trạng thái nguồn.

### 13.3. Các phạm vi mở rộng phải có kỳ vọng riêng

Ca không có chiết khấu, phí và thuế nên APC bằng giá trị mua được vốn hóa theo dữ kiện. Khi mở rộng:

| Yếu tố mới | Việc cần bổ sung |
|---|---|
| Thuế | Phân biệt phần được khấu trừ, phần vốn hóa và cách xác định theo thiết kế |
| Chi phí vận chuyển/lắp đặt | Căn cứ vốn hóa, phân bổ và nguồn chứng từ |
| Cash discount | Tác động tới asset/AP theo luồng và cấu hình |
| Ngoại tệ | Document/company/ledger currency, tỷ giá và chênh lệch |
| Nhiều nguyên tắc định giá | Ledger/area, phần được vốn hóa và phần expense khác nhau |
| Nhiều máy/nhiều asset | Quantity, account assignment distribution và phân bổ giá trị |
| AuC/settlement | Thời điểm tích lũy và chuyển sang completed asset |

Không lấy tổng invoice làm APC tuyệt đối khi có các yếu tố này. Bài tập cần ghi rõ dữ kiện thay vì áp kết quả 120 triệu của ca cơ sở.

## 14. Ma trận kiểm chứng và hồ sơ bằng chứng

### 14.1. Trình tự thực hành

1. Xác nhận edition/release, phạm vi và các dữ liệu thử đã được cấp.
2. Chọn đúng một nhánh, ghi kỳ vọng trước khi thao tác.
3. Đọc asset/supplier/G/L và account determination cần thiết.
4. Với MM, xác nhận PO item/asset assignment và valuated/non-valuated.
5. Thực hiện từng sự kiện; tại mỗi mốc mở lại chứng từ và ghi số liên kết.
6. Đối chiếu asset, source history, AP và G/L theo cùng phạm vi.
7. Phân tích ngoại lệ trước khi sửa hoặc ghi tiếp.
8. Kết luận từng tiêu chí; chỉ ghi “đã chạy” cho phần thực sự được thực hiện.

### 14.2. Bảng test

| Mã | Phép thử | Kỳ vọng của ca | Kết quả thực tế |
|---|---|---|---|
| A-01 | Tạo master nhánh A | Có hồ sơ, chưa tự có acquisition | Chưa thực hiện |
| A-02 | FI integrated AP 120 triệu | APC 120, supplier 120, liên kết đúng | Chưa thực hiện |
| B-01 | PO nhánh B | A/asset đúng; non-valuated không chọn | Chưa thực hiện |
| B-02 | Valuated GR | APC 120, GR/IR Có 120 theo ca; có accounting document | Chưa thực hiện |
| B-03 | Invoice bằng PO | Supplier 120, APC vẫn 120, GR/IR thuần ca 0 | Chưa thực hiện |
| B2-01 | Invoice 126 sau GR 120 | Điều chỉnh APC 6; cuối ca APC/supplier 126 | Chưa thực hiện |
| C-01 | Non-valuated GR | Có logistics receipt, chưa có APC/FI document do GR | Chưa thực hiện |
| C-02 | IR nhánh C 120 | Asset đúng tăng 120; supplier 120 | Chưa thực hiện |
| D-01 | Chỉ bước acquisition non-integrated | Có APC nhưng chưa suy ra AP invoice | Chưa thực hiện |
| D-02 | Đủ hai bước FI | APC 120, AP120, clearing thuần đúng cặp bằng 0 | Chưa thực hiện |
| DT-01 | Kiểm tra các ngày | Nguồn, posting và asset value date được giải thích | Chưa thực hiện |
| DU-01 | Tìm dấu hiệu trùng | Không có FI/MM invoice hoặc acquisition thứ hai cùng nghĩa vụ | Chưa thực hiện |
| RP-01 | So asset và G/L | Khớp company/ledger/currency/kỳ và nguồn | Chưa thực hiện |

Đây là tiêu chí kiểm thử, không phải biên bản chạy đã thành công. Các nhánh A/B/B2/C/D độc lập; không giữ bút toán của nhánh trước rồi tiếp tục nhánh sau trên cùng nghĩa vụ.

### 14.3. Thông tin lưu cho mỗi dòng kết quả

> **Mã nhánh và môi trường:**  
> **Edition/release và ứng dụng/giao dịch:**  
> **Company code, supplier, asset main/sub:**  
> **Ledger/accounting principle/area hoặc valuation view:**  
> **Nguồn PO/item, GR, logistics invoice nếu có:**  
> **Ngày nhận, document date, posting date, asset value date:**  
> **Kỳ vọng APC, supplier, GR/IR và clearing:**  
> **Số chứng từ thực tế và trạng thái:**  
> **Bút toán/dữ liệu đã mở lại:**  
> **Bộ lọc báo cáo:**  
> **Sai lệch và lý do đã xác nhận:**  
> **Đạt/chưa đạt/chưa thực hiện theo từng tiêu chí.**

Nếu chỉ phân tích tài liệu, có thể hoàn thành phần thiết kế kỳ vọng mà không có số chứng từ. Không điền các số giả thành bằng chứng SAP đã tạo.

## 15. Bài tập tự kiểm chứng

Các bài dùng số giả định và độc lập, trừ khi nói rõ mở rộng một nhánh. Không cộng vào một tài sản duy nhất.

### Bài 1 — Nhận hàng có định giá

PO mua 1 máy 90.000.000 VND, account assignment A và valuated GR. Đã post GR, chưa có invoice hoặc payment.

1. APC kỳ vọng là bao nhiêu?
2. Đối ứng kinh tế giản lược là gì?
3. Supplier invoice open item chưa có có chứng minh GR không có tác động kế toán không?
4. Cần giữ các chứng từ nào?

### Bài 2 — Invoice khác giá GR

Trong biến thể độc lập, GR đã ghi asset 90.000.000. Invoice sau đó là 94.000.000, chênh 4.000.000 được phép vốn hóa theo dữ kiện; không thuế, chiết khấu hoặc FX.

1. APC cần điều chỉnh thêm bao nhiêu?
2. APC và supplier liability cuối cùng là bao nhiêu?
3. Nếu người học post acquisition riêng 94.000.000 sau GR, APC sẽ sai thành bao nhiêu?
4. Vì sao số invoice không phải số phải cộng nguyên vẹn lần nữa vào APC?

### Bài 3 — Non-valuated GR

PO nhánh riêng 90.000.000 có chọn non-valuated goods receipt. Đã nhận hàng nhưng chưa IR. Người kiểm tra thấy APC bằng 0 và kết luận hỏng tích hợp.

1. Kết luận đã đủ căn cứ chưa?
2. Cần kiểm tra gì trên PO và source history?
3. Sự kiện nào vốn hóa asset trong luồng được mô tả?
4. Nếu qua ngày khóa kỳ mà chưa invoice, cần theo dõi vấn đề gì?

### Bài 4 — Nhầm app acquisition

Một người post acquisition 120.000.000 bằng luồng không tích hợp AP, thấy APC đúng rồi báo supplier đã có phải trả 120.000.000. Chưa nhập invoice AP.

1. Kết luận nào chưa có căn cứ?
2. Đối ứng acquisition có thể đang ở đâu trong mô hình của bài?
3. Cần chứng từ nào để hoàn thành hai mặt nghiệp vụ?
4. Có nên nhập một invoice MM thêm chỉ để “có supplier line” mà bỏ qua quy trình nguồn không?

### Bài 5 — Số dư trung gian bằng 0 nhưng sai tài sản

Invoice A 120.000.000 vào CL-TS. Acquisition B của một máy khác cũng Có CL-TS 120.000.000. Báo cáo tổng CL-TS bằng 0.

1. Số dư 0 có chứng minh đúng cặp nghiệp vụ không?
2. Cần nối các tham chiếu nào?
3. Cần mở lại thông tin nào trên asset và AP?
4. Vì sao chỉ kiểm tra trial balance có thể bỏ sót lỗi?

## 16. Gợi ý đối chiếu bài tập

### Bài 1

APC kỳ vọng là **90.000.000 VND**; tác động giản lược Nợ asset/TS-MAY, Có GR/IR **90.000.000**.

Chưa có supplier invoice không có nghĩa không có accounting effect. Giữ PO/item, GR/material document, accounting document phát sinh, asset transaction và dữ liệu ledger/tiền tệ/ngày đang đọc.

### Bài 2

Điều chỉnh thêm **4.000.000 VND**. APC cuối và supplier liability của ca là **94.000.000 VND**; GR/IR của phạm vi khớp đầy đủ trở về 0 theo giả định.

Nếu cộng acquisition riêng 94.000.000 sau GR 90.000.000, APC sẽ thành **184.000.000 VND**, sai mục tiêu. IR phải được đối chiếu với phần đã ghi ở GR và xử lý chênh, không coi invoice là một máy mới.

### Bài 3

Chưa đủ căn cứ kết luận hỏng. Đọc Non-Valuated Goods Receipt, account assignment, asset và GR/IR history. Trong luồng này GR có logistics receipt nhưng chưa tạo acquisition; **IR posted** là bước vốn hóa theo giá invoice.

Nếu qua khóa kỳ chưa invoice, cần nhận diện asset đã nhận/chưa invoice và đánh giá xử lý theo chính sách, phạm vi báo cáo và quy trình đóng kỳ. Không tự post thêm acquisition rồi để IR tương lai vốn hóa lần nữa.

### Bài 4

Chưa có bằng chứng supplier liability. Acquisition không tích hợp AP có thể Có tài khoản đối ứng CL-TS, không phải Có supplier.

Cần invoice AP theo đúng quy trình và đối chiếu với acquisition hiện hữu để hoàn tất hai mặt, cùng xử lý tài khoản trung gian theo khả năng của luồng. Không tạo một chuỗi MM không có căn cứ chỉ để sinh supplier line; trước hết xác định nguồn được doanh nghiệp thiết kế.

### Bài 5

Số dư tổng 0 chưa chứng minh đúng. Invoice A và acquisition B có thể bù nhau về tiền nhưng khác nghĩa vụ/tài sản.

Cần nối invoice supplier, asset main/sub, account assignment, chứng từ acquisition, tham chiếu và các chứng từ mua/nhận nếu có. Mở APC và nguồn asset, AP invoice và journal entry chi tiết.

Trial balance kiểm soát số tổng, không thay thế liên kết từng nghiệp vụ. Một ca mua tài sản chỉ đạt khi hiện vật/chứng từ nguồn, APC, phải trả và tài khoản trung gian đều có thể giải thích nhất quán trong đúng phạm vi.
