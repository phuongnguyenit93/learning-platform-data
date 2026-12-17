# Kiểm chứng điều chuyển, khấu hao, thanh lý và đảo chứng từ tài sản

Một tài sản giảm giá trị có thể do khấu hao, điều chuyển sang hồ sơ khác, thanh lý hoặc đảo một nghiệp vụ ghi sai. Các kết quả đều có thể làm số dư thay đổi nhưng mang ý nghĩa khác nhau. Nếu chỉ so net book value, người kiểm tra dễ kết luận đúng trong khi asset nguồn, tài khoản chi phí, phần phải thu hoặc lịch sử chứng từ vẫn sai.

Bài học thuộc module SAP_FUNCTIONAL, tập trung vào đối chiếu dữ liệu master, nghiệp vụ FI-AA và bút toán FI/CO liên quan. Trọng tâm là xác định giá trị trước và sau từng sự kiện, chọn đúng nguồn xử lý và giữ đủ dấu vết để giải thích kết quả.

Các mã, thời gian và số tiền là **dữ liệu giả định phục vụ học tập**. Bài chưa chạy SAP, chưa ghi bút toán thật và không đưa ra chính sách vốn hóa, thuế hoặc thanh lý cho một doanh nghiệp cụ thể.

Sau bài học, người học cần:

- Phân biệt thay đổi nơi sử dụng với chuyển giá trị giữa các asset.
- Kiểm tra APC, khấu hao lũy kế và giá trị còn lại ở cả bên gửi/bên nhận.
- Phân biệt planned depreciation với depreciation đã posted.
- Đối chiếu thanh lý có/không doanh thu và phần phải thu khách hàng.
- Chọn đúng cách đảo hoặc điều chỉnh theo nguồn, trạng thái và loại chứng từ.
- Giải thích kết quả theo từng ledger/phạm vi định giá, không cộng các định giá song song.

## 1. Phân loại nghiệp vụ trước khi xem bút toán

| Nghiệp vụ | Mục tiêu | Điều cần chứng minh |
|---|---|---|
| Thay đổi dữ liệu theo thời gian | Chuyển bộ phận sử dụng hoặc đặc tính tổ chức của cùng hồ sơ asset | Interval hiệu lực đúng, phân bổ đúng và mọi tác động liên quan được giải thích |
| Điều chuyển giá trị asset | Chuyển toàn bộ/một phần giá trị từ asset nguồn sang asset đích | Bên gửi giảm, bên nhận tăng đúng; tổng theo thiết kế không bị mất hoặc tăng hai lần |
| Khấu hao định kỳ | Phân bổ giá trị theo điều khoản và kỳ | Đúng planned/posted amount, tài khoản và đối tượng chi phí |
| Thanh lý có doanh thu | Loại tài sản/phần tài sản và ghi kết quả bán | Giảm giá trị đúng, giá bán đúng, lãi/lỗ đúng, AR hoặc clearing đúng |
| Thanh lý không doanh thu | Loại tài sản không có khoản bán, ví dụ scrapping | Xóa đúng phần giá trị, ghi tổn thất theo thiết kế |
| Đảo chứng từ | Hủy tác động của một nghiệp vụ đã ghi sai | Đúng nguồn và liên kết, khôi phục giá trị phù hợp, xử lý đủ phần liên quan |

Không dùng scrapping để sửa một acquisition ghi nhầm. Scrapping diễn tả việc loại tài sản không có doanh thu, còn reversal diễn tả hủy nghiệp vụ sai. Chọn loại khác có thể đưa số tiền vào sai nhóm báo cáo và giữ lịch sử không đúng bản chất.

Tương tự, đổi cost center không tự là bán tài sản cho bên khác. Nếu không có thay đổi pháp nhân và chỉ đổi nơi sử dụng, cần xem chức năng master/time-dependent assignment phù hợp trước khi tạo giao dịch bán.

SAP phân biệt retirement tích hợp AR, retirement có doanh thu qua clearing và retirement không doanh thu; các luồng có ứng dụng và phần chứng từ liên quan khác nhau. [SAP Help – Retirement](https://help.sap.com/docs/SAP_S4HANA_CLOUD/3e5fcf2c768746049b5627bd5a42f720/a7886752458a712de10000000a44176d.html)

## 2. Bộ dữ liệu gốc và cách tách các nhánh

### 2.1. Giá trị gốc dùng để tính

| Thuộc tính | Giá trị giả định |
|---|---|
| Company code | AA05 |
| Asset nguồn | Máy kiểm định A; số main/sub thực tế phải lấy từ sandbox |
| Asset class | Nhóm máy móc, mapping đã được xác nhận |
| Đối tượng chi phí | CC-OPS |
| Currency | VND cho giao dịch, company code và phép tính minh họa |
| APC | 120.000.000 VND |
| Ngày bắt đầu khấu hao của ca | 01/01/2025 |
| LOCAL | Đường thẳng 60 tháng, không giá trị còn lại |
| GROUP, nhánh định giá song song | Đường thẳng 48 tháng, không giá trị còn lại |
| Mốc đã ghi đủ khấu hao | Hết 30/06/2026, 18 tháng |
| LOCAL khấu hao lũy kế | 36.000.000 |
| LOCAL NBV | 84.000.000 |
| GROUP khấu hao lũy kế | 45.000.000 |
| GROUP NBV | 75.000.000 |

Phép tính LOCAL: 120.000.000 / 60 = 2.000.000 mỗi tháng; 18 tháng là 36.000.000; NBV = 120.000.000 − 36.000.000 = 84.000.000.

Phép tính GROUP: 120.000.000 / 48 = 2.500.000 mỗi tháng; 18 tháng là 45.000.000; NBV = 75.000.000.

Giả định không có thuế, FX, phí, khấu hao đặc biệt, revaluation hoặc nghiệp vụ khác. Chỉ dùng các số này khi sandbox đã có dữ liệu tương đương và đúng phạm vi.

### 2.2. Các nhánh độc lập

| Nhánh | Nội dung | Mốc dùng để tính |
|---|---|---|
| T1 | Điều chuyển toàn bộ trong cùng company code, bảo toàn giá trị lịch sử | Ngay sau giá trị 30/06, không thêm khấu hao giữa hai bước |
| T2 | Điều chuyển 25% theo cùng giả định | Cùng dữ liệu gốc, không làm sau T1 |
| D | Khấu hao riêng tháng 07/2026, không transfer/retirement | Mở rộng sau dữ liệu gốc |
| S1 | Bán toàn bộ, giá 90.000.000 | NBV tại retirement được xác nhận là 84.000.000 LOCAL |
| S2 | Thanh lý không doanh thu toàn bộ | Cùng NBV gốc, độc lập với S1 |
| S3 | Bán 25%, giá 24.000.000 | Proportional values của dữ liệu gốc |
| R | Đảo một nghiệp vụ thử được nêu rõ, chưa có tác động tiếp theo | Chỉ trong nhánh đã chuẩn bị riêng |

Các nhánh S/T giả định quy tắc ngày/period control cho kết quả NBV tại giao dịch đúng như bảng gốc, không phát sinh thêm khấu hao chưa đưa vào phép tính. Đây là điều kiện của bài, không phải quy tắc “retirement ngày 01/07 luôn không có khấu hao tháng 07”.

Không thực hiện S1 sau D rồi vẫn dùng NBV 84.000.000. Nếu đã post thêm khấu hao tháng 07 thì NBV đã khác, cần đặt lại dữ liệu hoặc lập kỳ vọng mới.

## 3. Đọc APC, khấu hao lũy kế và NBV đúng dấu

Trong bảng học tập, khấu hao lũy kế được trình bày là số dương để tính:

> NBV = APC − khấu hao lũy kế và các điều chỉnh giảm liên quan.

Một màn hình SAP có thể hiển thị depreciation hoặc retirement bằng dấu âm. Khi đối chiếu, đọc ý nghĩa Nợ/Có và loại value, không ép mọi trường phải cùng dấu với bảng.

| Chỉ tiêu LOCAL tại mốc gốc | Số học tập |
|---|---:|
| APC | 120.000.000 |
| Khấu hao lũy kế | 36.000.000 |
| NBV | 84.000.000 |

Nếu báo cáo chỉ hiện NBV 84.000.000, chưa đủ chứng minh APC và accumulated depreciation đúng. Ví dụ APC 110.000.000 và accumulated depreciation 26.000.000 cũng cho NBV 84.000.000 nhưng lịch sử và nhóm giá trị sai.

Bởi vậy mọi kiểm chứng transfer/retirement phải giữ riêng các thành phần, không chỉ một ô NBV. Cần đối chiếu thêm tài khoản, ledger, currency và ngày báo cáo.

Manage Fixed Assets hỗ trợ xem master và asset values theo định giá, gồm APC, accumulated depreciation và NBV. Cần phân biệt phần giá trị thực tế với phần kế hoạch trong cùng màn hình. [SAP Help – Manage Fixed Assets](https://help.sap.com/docs/SAP_S4HANA_CLOUD/3e5fcf2c768746049b5627bd5a42f720/aec7ecb2ee11437bbbc2041572be9612.html?q=Post+Asset+Revaluation)

## 4. Chuẩn bị trước mọi thao tác

### 4.1. Phạm vi kỹ thuật và dữ liệu

Ghi edition/release, mô hình Asset Accounting, company code, asset main/sub, ledger/accounting principle, depreciation area hoặc valuation view, currency, fiscal year và kỳ.

Không tự gọi area 01 là LOCAL hay area 32 là GROUP nếu chưa đọc cấu hình. LOCAL/GROUP trong bài là nhãn nghiệp vụ, không phải khóa nhập bắt buộc.

Mô hình Universal Parallel Accounting có cấu trúc và logic ghi sổ theo ledger khác một số mô hình FI-AA trước đó; bảng bút toán dưới đây mô tả mục tiêu kinh tế hoặc giả định được nêu, không bắt mọi release tạo cùng số chứng từ. [SAP Help – Universal Parallel Accounting](https://help.sap.com/docs/SAP_S4HANA_ON-PREMISE_UPA/e55549ee96814207af9232a7688dd64a/9dcffed7a95741f9abe0db8bfd8a7f81.html?locale=en-US&state=PRODUCTION&version=2025.1_UPA)

### 4.2. Trạng thái trước thử

| Nội dung | Phải xác nhận |
|---|---|
| Giá trị nguồn | APC, accumulated depreciation, NBV, quantity nếu quản lý |
| Master | Class, account determination, cost center/time interval và điều khoản |
| Các nghiệp vụ đã có | Acquisition, transfer, retirement, adjustment, depreciation posting |
| Kỳ và năm | Quyền ghi sổ G/L và trạng thái fiscal year trong FI-AA |
| Chứng từ ngoài AA | Supplier/customer invoice, payment, clearing, MM/SD source nếu có |
| Phê duyệt | Mục đích điều chuyển/thanh lý/đảo, người có thẩm quyền |
| Dữ liệu đích | Asset receiver hoặc khách hàng/clearing đúng theo nhánh |

Không chỉnh nguyên giá hoặc khấu hao lũy kế bằng tay chỉ để đưa asset thật về bộ số của bài. Dùng dữ liệu đào tạo có chuẩn bị hoặc ghi rõ khác biệt và tính lại kỳ vọng.

### 4.3. Simulation và readback

Nếu ứng dụng hỗ trợ simulation/test run, dùng nó để xem tài khoản, giá trị và phạm vi trước post. Sau post vẫn phải mở lại asset/journal entry/log từ số chứng từ thực tế; preview đúng chưa chứng minh dữ liệu cuối được lưu đúng.

Không dùng phép thử gây tác động tiền thực hoặc gửi hóa đơn thật cho khách. Phần AR và clearing trong bài chỉ cần được mô phỏng hoặc thực hiện trên dữ liệu thử được phép.

## 5. Điều chuyển khác thay đổi cost center

### 5.1. Cùng hồ sơ asset, đổi phân bổ tổ chức

Nếu máy vẫn là cùng đối tượng và chỉ chuyển bộ phận, dữ liệu cost center có thể được quản lý theo khoảng thời gian. Cần giữ ngày hiệu lực và lịch sử; không dùng master hiện tại để giải thích chi phí mọi kỳ trước.

SAP Learning mô tả việc tạo interval mới cho cost center để bảo toàn lịch sử phân bổ. [SAP Learning – Making Changes to Asset Master Data](https://learning.sap.com/courses/asset-accounting-processes/making-changes-to-asset-master-data_ec0e32bb-535c-40f0-bd79-167d99a59273)

Nếu chuyển CC-OPS sang CC-LAB từ 01/07, cần kiểm tra interval cũ đến 30/06 và interval mới từ 01/07. Việc có interval đúng không tự chứng minh các khấu hao đã post trước đó được chuyển lại.

Thay cost center có thể kéo theo profit center/segment và tác động liên quan bảng cân đối theo mô hình. SAP có trường hợp tạo transfer posting khi thay dữ liệu tổ chức liên quan; không khẳng định mọi master change đều không có journal entry. [SAP Learning – Analyzing and Correcting Capitalized Assets](https://learning.sap.com/courses/asset-accounting-processes/analyzing-and-correcting-capitalized-assets_c3b6842c-994f-4475-b9b4-ee5c0e5ec608)

### 5.2. Chuyển giá trị sang asset khác

Điều chuyển giữa asset nguồn và đích dùng khi cần chuyển toàn bộ/một phần giá trị theo quy trình, chẳng hạn reclassification hoặc quản lý riêng một thành phần.

SAP Best Practices mô tả transfer within company code từ một asset master sang asset khác, có thể dùng để xử lý phân loại/account assignment sai. Phải chọn đúng app được hỗ trợ trong release. [SAP Help – Asset Accounting: Transfer Within Company Code](https://help.sap.com/doc/ba534ffbb618fcced32383b7ba43e501/2608/en-US/J62_S4CLD2608_BPD_EN_GR.pdf#page=61)

Không chỉ sửa description của asset nguồn để coi đã chuyển giá trị. Receiver phải có master, điều khoản và mapping phù hợp; sender/receiver đều cần được mở lại sau posting.

## 6. Nhánh T1 — điều chuyển toàn bộ trong cùng company code

### 6.1. Giả định phương pháp và mục tiêu

T1 giả định chuyển toàn bộ từ asset nguồn sang asset receiver chưa có giá trị, cùng AA05. Phương pháp được xác nhận là **bảo toàn APC và accumulated depreciation lịch sử**; không có giá bán, thuế, lãi/lỗ hoặc phát sinh khấu hao giữa hai ảnh chụp.

| Chỉ tiêu LOCAL | Nguồn trước | Đích trước | Nguồn sau | Đích sau |
|---|---:|---:|---:|---:|
| APC | 120.000.000 | 0 | 0 | 120.000.000 |
| Accumulated depreciation | 36.000.000 | 0 | 0 | 36.000.000 |
| NBV | 84.000.000 | 0 | 0 | 84.000.000 |

Các số sau là kết quả mong đợi của phương pháp đã chọn, không phải quy tắc cho mọi transfer variant. Nếu hệ thống dùng cách nhận net book value thay vì giá lịch sử, phải dùng kỳ vọng khác và giải thích căn cứ.

### 6.2. Đối chiếu hai phía và tổng

Ba phép kiểm:

1. Nguồn giảm đủ phần được chuyển, không chỉ giảm NBV.
2. Đích nhận đúng APC/accumulated depreciation theo phương pháp.
3. Tổng hai asset giữ 120.000.000 APC, 36.000.000 accumulated depreciation, 84.000.000 NBV trong LOCAL.

Một sender về 0 chưa đủ. Nếu receiver không có giá trị, tài sản có thể bị thiếu ở phạm vi báo cáo hoặc nguồn xử lý sai. Receiver đúng NBV nhưng sai thành phần cũng chưa đạt T1.

### 6.3. Tác động G/L phụ thuộc đích và phân loại

Nếu nguồn/đích dùng cùng tài khoản, tổng số dư G/L có thể không thay đổi dù asset values đã chuyển. Nếu khác class/account determination hoặc đặc tính tổ chức liên quan, có thể có bút toán phân loại lại theo cấu hình.

Không kết luận “không có thay đổi tổng G/L nên transfer chưa post”. Cần xem asset transactions, sender/receiver và journal entry theo đúng phạm vi.

Sau transfer, kiểm tra useful life, depreciation start, phần thời gian đã khấu hao và planned values trên receiver. Nhận asset mới không được mặc định làm khấu hao bắt đầu lại từ 0 hoặc làm máy có thêm 60 tháng nếu thiết kế phải tiếp tục lịch sử cũ.

### 6.4. Ngoài company code là phạm vi khác

Điều chuyển qua company code có thể khác phương pháp gross/net, đối ứng và quy tắc giao dịch giữa các pháp nhân. Không dùng bảng bảo toàn T1 để dự đoán mọi bút toán intercompany.

SAP mô tả các lựa chọn gross/net và transfer variant trong intercompany transfer; cần xem nguồn, đích và mục tiêu định giá. [SAP Help – Manual Intercompany Asset Transfer](https://help.sap.com/docs/SAP_ERP/b350210eef6443b6bb3a155840ff905c/473cde531ed3424de10000000a174cb4.html)

Bài không yêu cầu ghi một intercompany transfer cụ thể. Nếu mở rộng thực hành, phải có dữ kiện hai company code, nguyên tắc định giá, currency và quan hệ giao dịch riêng.

## 7. Nhánh T2 — điều chuyển 25% theo phương pháp bảo toàn lịch sử

T2 độc lập với T1. Bắt đầu lại từ nguồn APC 120 triệu, accumulated depreciation 36 triệu và NBV 84 triệu của LOCAL; receiver ban đầu bằng 0.

### 7.1. Tính phần chuyển

| Chỉ tiêu | Tổng nguồn trước | Chuyển 25% | Còn lại 75% |
|---|---:|---:|---:|
| APC | 120.000.000 | 30.000.000 | 90.000.000 |
| Accumulated depreciation | 36.000.000 | 9.000.000 | 27.000.000 |
| NBV | 84.000.000 | 21.000.000 | 63.000.000 |

Kiểm soát: 30.000.000 − 9.000.000 = 21.000.000; 90.000.000 − 27.000.000 = 63.000.000; 21.000.000 + 63.000.000 = 84.000.000.

Khi xem simulation, xác nhận tỷ lệ/amount đang áp vào thành phần nào. Nhập 21 triệu vào trường APC amount sẽ không đồng nghĩa “chuyển NBV21 triệu”. Nếu giao diện có lựa chọn partial by amount/by percentage, đọc đúng định nghĩa của trường.

### 7.2. Kỳ vọng sau transfer

| Đối tượng | APC | Accumulated depreciation | NBV |
|---|---:|---:|---:|
| Nguồn | 90.000.000 | 27.000.000 | 63.000.000 |
| Đích | 30.000.000 | 9.000.000 | 21.000.000 |
| **Tổng LOCAL** | **120.000.000** | **36.000.000** | **84.000.000** |

Nếu có quantity, phải xác định đơn vị và phạm vi phân bổ. Không suy mọi phương pháp transfer theo quantity đều có cùng logic với tỷ lệ. Trong các app mới, quantity có thể được cập nhật thêm mà không tự quyết định transfer percentage; cần đọc đúng chức năng đang dùng.

Phép thử số lượng phải được thiết kế riêng khi asset chứa nhiều hiện vật. Không chuyển “0,25 máy” chỉ vì đang chuyển 25% giá trị nếu dữ liệu vật lý không có ý nghĩa đó.

## 8. Nhánh D — kiểm chứng khấu hao định kỳ

### 8.1. Kế hoạch khác ghi sổ

Nhánh D dùng asset gốc và tiếp tục tháng 07/2026, không có transfer hoặc retirement. Kỳ vọng:

| Chỉ tiêu | LOCAL | GROUP |
|---|---:|---:|
| Khấu hao một tháng 07 | 2.000.000 | 2.500.000 |
| Accumulated depreciation sau 07 | 38.000.000 | 47.500.000 |
| NBV sau 07 | 82.000.000 | 72.500.000 |
| APC sau 07 | 120.000.000 | 120.000.000 |

Recalculate Depreciation và Depreciation Posting Run là hai bước khác nhau. SAP mô tả job tính lại planned depreciation, còn việc ghi sổ thực hiện bằng posting run. [SAP Help – Recalculate Depreciation](https://help.sap.com/docs/SAP_S4HANA_CLOUD/6b39bd1d0e5e4099a5b65d835c29c696/d3357657a11a0522e10000000a44147b.html?locale=en-US&state=PRODUCTION&version=2608.500)

Nếu chỉ thấy planned 2 triệu, chưa kết luận expense đã vào G/L. Kiểm tra posted value, job và journal entry thực tế.

### 8.2. Tham số job và kết quả

Trong Public Edition, Schedule Asset Accounting Jobs (F1914) có template Depreciation Posting Run, cho phép xác định company code, năm/kỳ, chế độ test và phạm vi ledger theo chức năng của phiên bản. Phải đọc log sau chạy. [SAP Help – Manage Depreciation Run](https://help.sap.com/docs/s4hana-cloud-best-practices/asset-accounting-j62-pe/manage-depreciation-run?locale=en-US&state=PRODUCTION&version=2608)

Trước khi post, kiểm tra:

- Kỳ G/L và năm FI-AA phù hợp còn mở.
- Đúng năm/kỳ/ledger và dữ liệu asset.
- Đã tính lại khi cần theo luồng thực tế.
- Test run không có lỗi chưa được giải thích.
- Expense G/L, accumulated depreciation G/L và cost center đúng.
- Không vô tình chạy một phạm vi rộng hơn dữ liệu thử được cấp.

Không copy bộ lọc một release thành cam kết mọi phiên bản hỗ trợ chọn từng asset giống nhau. Hãy ghi đúng tham số thực tế có sẵn.

### 8.3. Bút toán kinh tế của tháng 07

| Phạm vi | Đối tượng | Nợ (VND) | Có (VND) |
|---|---|---:|---:|
| LOCAL | Chi phí khấu hao; CC-OPS | 2.000.000 | 0 |
| LOCAL | Khấu hao lũy kế | 0 | 2.000.000 |
| GROUP | Chi phí khấu hao theo mapping | 2.500.000 | 0 |
| GROUP | Khấu hao lũy kế theo mapping | 0 | 2.500.000 |

Không cộng 2 triệu và 2,5 triệu để báo một expense4,5 triệu của một nguyên tắc kế toán. Chúng là hai định giá song song của cùng asset.

Nếu cost center sai nhưng tổng khấu hao đúng, cần xử lý account assignment theo thời gian/derivation. Nếu G/L sai, kiểm tra account determination. Nếu số tiền sai, đọc ngày, key/profile, useful life, residual value và các nghiệp vụ khác.

### 8.4. Chạy lại không có nghĩa ghi thêm toàn bộ mức tháng

Phép thử chạy lại cần ghi trạng thái trước, dữ liệu thay đổi và kết quả tăng thêm. Với ca không có thay đổi sau một posting thành công, không được tạo thêm khấu hao toàn tháng chỉ vì người dùng bấm chạy lần nữa.

Một log không tạo chứng từ mới có thể đúng nếu không còn chênh lệch cần post. Nếu có điều khoản hoặc acquisition/retirement mới, số tăng thêm cần được giải thích theo planned/posted và quy tắc phân bổ.

SAP mô tả catch-up và smoothing là các cách phân bổ chênh giữa giá trị kế hoạch và đã post trong cơ chế áp dụng. Không mặc định mọi correction sẽ rơi nguyên vào một kỳ hoặc chia đều nếu chưa đọc thiết lập. [SAP Help – Depreciation Smoothing and Catch Up](https://help.sap.com/docs/SUPPORT_CONTENT/fiaccounting/3361878502.html)

Trong bài, không thay useful life giữa kỳ. Đây chỉ là lưu ý khi mở rộng phép thử; số 2 triệu/2,5 triệu của ca cơ sở không phải kỳ vọng cho một asset đã thay điều khoản.

## 9. Nhánh S1 — bán toàn bộ tài sản có doanh thu

### 9.1. Chốt NBV tại ngày retirement

S1 độc lập với D và các transfer. Trước retirement, LOCAL có APC 120 triệu, accumulated depreciation 36 triệu, NBV 84 triệu. Giá bán giả định90 triệu, không thuế/phí/FX.

Phải xác nhận NBV 84 triệu tại chính ngày retirement sau khi xét period control và các planned/posted adjustment liên quan. Không chỉ dùng một số dư chụp ở kỳ khác.

Lãi/lỗ của ca:

**90.000.000 − 84.000.000 = lãi 6.000.000 VND**.

Giá bán không phải nguyên giá bị loại. Để bỏ toàn bộ asset, cần xử lý cả APC 120 triệu và accumulated depreciation 36 triệu.

### 9.2. Tác động kế toán giản lược

Đối với nhánh bán qua clearing, một cách thể hiện kinh tế thuần:

| Đối tượng | Nợ (VND) | Có (VND) |
|---|---:|---:|
| Clearing bán tài sản | 90.000.000 | 0 |
| Khấu hao lũy kế được loại | 36.000.000 | 0 |
| APC được loại | 0 | 120.000.000 |
| Lãi thanh lý | 0 | 6.000.000 |
| **Tổng** | **126.000.000** | **126.000.000** |

Bảng không bắt mọi app tạo đúng một chứng từ bốn dòng. Một số thiết kế dùng tài khoản doanh thu và đối ứng trung gian rồi kết chuyển kết quả. Cần đọc trọn chuỗi G/L để giải thích ảnh hưởng thuần.

### 9.3. Integrated AR khác retirement qua clearing

Post Asset Retirement (F7107) hỗ trợ retirement có doanh thu không tích hợp AR, ghi qua clearing; retirement không doanh thu là lựa chọn khác trong cùng ứng dụng. Nó không tự tạo customer invoice của nhánh bán. [SAP Help – Post Asset Retirement](https://help.sap.com/docs/SAP_S4HANA_CLOUD/3e5fcf2c768746049b5627bd5a42f720/c77245b8f1c34fcf99e3a88b072925f1.html?q=%22Post+asset+Aquisition+f6488%22)

Nếu dùng luồng này, phải kiểm tra phần customer invoice riêng theo thiết kế và nối đúng khoản clearing. Thấy asset về 0 không chứng minh doanh nghiệp đã có khoản phải thu 90 triệu hoặc tiền đã thu.

Post Retirement (Integrated AR) – With Customer (F-92) là luồng retirement tích hợp với khách hàng được SAP mô tả. Cần chỉ rõ khách hàng, asset và giá bán, cùng dữ liệu loại bỏ tương ứng. [SAP Help – Post Retirement Integrated AR](https://help.sap.com/docs/SAP_S4HANA_CLOUD/3e5fcf2c768746049b5627bd5a42f720/3776d953292a424de10000000a174cb4.html?locale=en-US&q=budget+quantity&state=PRODUCTION&version=2608.500)

Không thực hiện cả hai cách như hai lần retirement cho cùng asset. Chúng là hai lựa chọn quy trình để so sánh hoặc triển khai, cần tách dữ liệu thử.

### 9.4. Kết quả sau retirement và phần còn ngoài AA

| Chỉ tiêu LOCAL | Kỳ vọng sau full retirement |
|---|---:|
| APC còn lại trên asset | 0 |
| Accumulated depreciation còn lại | 0 |
| NBV còn lại | 0 |
| Giá bán của ca | 90.000.000 |
| Lãi | 6.000.000 |

Bảng AA đúng chưa chứng minh khách đã thanh toán90 triệu. Nếu còn AR open, bộ phận phải thu tiếp tục theo dõi. Nếu đã nhận tiền, cần receipt/clearing và đối chiếu ngân hàng riêng.

Không xóa asset master để làm hồ sơ “không còn tồn”. Giữ lịch sử retirement, trạng thái/ngày phù hợp và liên kết chứng từ theo quy trình.

## 10. Nhánh S2 — thanh lý không doanh thu

S2 độc lập: cùng asset gốc và LOCAL NBV 84 triệu, nhưng không có khoản bán. Dùng ví dụ scrapping để phân biệt với sale.

| Đối tượng | Nợ (VND) | Có (VND) |
|---|---:|---:|
| Khấu hao lũy kế được loại | 36.000.000 | 0 |
| Lỗ/tổn thất retirement không doanh thu | 84.000.000 | 0 |
| APC được loại | 0 | 120.000.000 |

Sau xử lý đúng, asset không còn APC, accumulated depreciation và NBV của phần đã loại. Lỗ theo dữ kiện là **84.000.000**, không phải120 triệu vì phải loại cả depreciation đã tích lũy.

Không tạo customer invoice0 hoặc receipt84 triệu để mô tả scrapping. Không có tiền thu là một điều kiện nghiệp vụ, không phải lỗi cần bù bằng bút toán ngân hàng.

Phải có căn cứ và phê duyệt loại bỏ hiện vật theo quy trình. Một asset bị hỏng chưa tự cho phép người dùng ghi retirement không doanh thu mà bỏ qua xử lý tài sản và trách nhiệm liên quan.

## 11. Nhánh S3 — retirement 25% có giá bán

S3 độc lập với T2: cùng tỷ lệ 25% nhưng kết quả nghiệp vụ khác. T2 chuyển giá trị sang asset đích; S3 loại giá trị khỏi danh mục và có khoản bán24 triệu.

### 11.1. Tính giá trị bị loại và còn lại

| Chỉ tiêu LOCAL | Loại 25% | Còn 75% |
|---|---:|---:|
| APC | 30.000.000 | 90.000.000 |
| Accumulated depreciation | 9.000.000 | 27.000.000 |
| NBV | 21.000.000 | 63.000.000 |

Giá bán24 triệu nên lãi: **24.000.000 − 21.000.000 = 3.000.000**.

| Đối tượng | Nợ (VND) | Có (VND) |
|---|---:|---:|
| Clearing/đối tượng khoản bán theo luồng | 24.000.000 | 0 |
| Accumulated depreciation bị loại | 9.000.000 | 0 |
| APC bị loại | 0 | 30.000.000 |
| Lãi thanh lý | 0 | 3.000.000 |

Kỳ vọng asset vẫn còn NBV 63 triệu. Nếu toàn bộ asset về 0, phải kiểm tra đã chọn Complete Retirement thay partial hay không.

### 11.2. Quantity và percentage phải được đọc đúng app

Trong F7107, SAP nêu partial retirement có thể theo amount hoặc percentage; quantity nhập thêm không tự quyết định retirement percentage. Cần đọc đúng loại retirement và phạm vi current/prior-year acquisition. [SAP Help – Post Asset Retirement](https://help.sap.com/docs/SAP_S4HANA_CLOUD/3e5fcf2c768746049b5627bd5a42f720/c77245b8f1c34fcf99e3a88b072925f1.html?q=%22Post+asset+Aquisition+f6488%22)

Không suy rằng nhập quantity 1 luôn loại đúng 25% giá trị. Logic khác có thể tồn tại ở luồng tích hợp hoặc giao diện truyền thống; phải xác nhận app và trường đang dùng.

Nếu asset gộp nhiều máy có giá khác nhau, tỷ lệ 25% giá trị không tự chứng minh đúng một máy cụ thể. Phải có căn cứ phân bổ và nhận diện hiện vật.

### 11.3. Current year và prior year

Asset gốc bắt đầu năm 2025, phép thử năm 2026 nên nguồn giá trị thuộc nhóm prior-year theo dữ kiện. Nếu còn các acquisition bổ sung trong2026, cần xác định phần nào bị loại và thứ tự xử lý.

Không chọn đại một transaction type hoặc year-of-acquisition chỉ để hết lỗi. Việc chọn sai có thể làm báo cáo asset history sheet và thành phần giá trị khác mục tiêu dù tổng retirement gần đúng.

## 12. Định giá song song có thể cho lãi/lỗ khác nhau

Cùng nhánh S1 bán 90 triệu, LOCAL NBV 84 triệu cho lãi 6 triệu; GROUP NBV 75 triệu cho lãi 15 triệu. Đây là kết quả có thể đúng khi hai nguyên tắc đã có điều khoản khấu hao khác nhau theo dữ kiện.

| Phạm vi | APC | Accumulated depreciation | NBV tại retirement | Giá bán | Lãi |
|---|---:|---:|---:|---:|---:|
| LOCAL | 120.000.000 | 36.000.000 | 84.000.000 | 90.000.000 | 6.000.000 |
| GROUP | 120.000.000 | 45.000.000 | 75.000.000 | 90.000.000 | 15.000.000 |

Không sửa GROUP về lãi 6 triệu chỉ để giống LOCAL. Cũng không cộng hai lãi thành 21 triệu để báo một kết quả bán của một nguyên tắc.

Khi ledger có fiscal year variant khác, current/prior-year hoặc kỳ mở có thể khác. SAP mô tả các ảnh hưởng của alternative fiscal year variant tới giao dịch asset và depreciation; phải kiểm tra phạm vi từng ledger. [SAP Help – Alternative Fiscal Year Variant and Its Effects on Transactions](https://help.sap.com/docs/SAP_S4HANA_CLOUD/3e5fcf2c768746049b5627bd5a42f720/98d305b8e50e4772bca32f1b2ef724ea.html)

Bảng song song là biến thể của cùng giao dịch, không phải một lần bán asset hai lần. Khi thấy journal entries theo nhiều ledger, cần phân biệt giá trị song song với bản ghi trùng.

## 13. Đảo chứng từ phải bắt đầu từ nguồn nghiệp vụ

### 13.1. Nhận diện cái cần hủy

| Nguồn nghiệp vụ | Hướng kiểm tra trước |
|---|---|
| Nghiệp vụ AA không tích hợp | Chứng từ trong asset value display và chức năng reversal AA |
| Retirement tích hợp AR | Chứng từ retirement/customer, trạng thái clearing và chức năng reversal thích hợp |
| Acquisition từ MM | GR/IR/invoice nguồn và luồng correction/reversal của nguồn |
| Settlement AuC | Đối tượng settlement và asset gửi/nhận theo quy trình |
| Depreciation posting run | Điều khoản/kết quả tính và phương pháp điều chỉnh depreciation, không coi là chứng từ AA thông thường |

SAP mô tả reversal từ asset valuation trong Manage Fixed Assets cho các nghiệp vụ phù hợp, phân biệt non-integrated và integrated posting. Cần kiểm tra posting date, lý do và xem kết quả trước khi post. [SAP Help – Reverse Journal Entries](https://help.sap.com/docs/SAP_S4HANA_CLOUD/0fa84c9d9c634132b7c4abb9ffdd8f06/d2e8595c5ca74db486f194273dd9369c.html)

Không dùng một journal entry thủ công có Nợ/Có ngược làm bằng chứng đã reversal đúng nguồn. Bút toán bù có thể làm G/L net0 nhưng asset values, AR/AP hoặc lịch sử MM vẫn không được sửa.

### 13.2. Trạng thái và phụ thuộc cần đọc

Trước reversal, xác định:

1. Chứng từ gốc nào, company code/năm nào và ledger nào.
2. Đã có reversal trước đó chưa.
3. Có transaction sau đó phụ thuộc vào acquisition/transfer/retirement này không.
4. Có depreciation đã posted hoặc giá trị tính lại liên quan không.
5. Có invoice/payment/clearing bên AR/AP đã phát sinh không.
6. Kỳ/năm và ngày đảo nào được phép theo thiết kế.
7. Sau đảo, các đối tượng nào phải khôi phục và đối tượng nào cần xử lý riêng.

Không tự mở kỳ hoặc đổi ngày để vượt thông báo. Ghi rõ điều kiện bị chặn và cách xử lý được chủ quy trình phê duyệt.

### 13.3. Nguồn ngoài FI không đảo như mọi journal entry trực tiếp

Manage Journal Entries có điều kiện reversal theo nguồn/reference type. Nút Reverse không dùng được có thể là hành vi đúng với chứng từ sinh từ ứng dụng khác; cần đi theo nguồn thích hợp. [SAP KBA 2886994 – Reverse button greyed out](https://userapps.support.sap.com/sap/support/knowledge/en/2886994)

Nếu acquisition có nguồn MM, không đảo riêng một phần G/L rồi để GR/IR/PO history và asset vẫn giữ nghiệp vụ. Nếu retirement có AR, cũng không chỉ sửa asset mà quên khoản phải thu hoặc tiền đã nhận.

### 13.4. Reversal không hủy giao dịch ngoài hệ thống

Đảo retirement có thể khôi phục giá trị kế toán nhưng không tự thu hồi hiện vật đã giao, hủy mọi hóa đơn đã gửi hoặc trả lại tiền khách. Các phần đó cần được xác định theo luồng thực tế.

Nếu customer item đã clearing, cần kiểm tra reset/đảo clearing hoặc chứng từ liên quan theo trường hợp. Không áp một quy tắc chung cho mọi nguồn hoặc tự coi customer open lại là bằng chứng ngân hàng chưa nhận tiền.

## 14. Nhánh R — đảo một partial retirement ghi nhầm

R được chuẩn bị riêng: asset LOCAL bắt đầu120 triệu APC,36 triệu accumulated depreciation, NBV 84 triệu. Người dùng ghi nhầm **retirement 25% có doanh thu24 triệu qua clearing**, trong khi không có giao dịch bán thực tế. Chưa tạo customer invoice, chưa nhận tiền, chưa có depreciation hoặc transaction sau đó.

Mục tiêu là hủy tác động nghiệp vụ ghi nhầm bằng reversal phù hợp, không phải dùng scrapping hoặc acquisition mới để bù.

### 14.1. Trước và sau retirement sai

| Chỉ tiêu | Trước sai | Sau retirement sai |
|---|---:|---:|
| APC trên asset | 120.000.000 | 90.000.000 |
| Accumulated depreciation trên asset | 36.000.000 | 27.000.000 |
| NBV | 84.000.000 | 63.000.000 |
| Clearing phát sinh do retirement | 0 | Nợ 24.000.000 |
| Lãi phát sinh do retirement | 0 | Có 3.000.000 |

Các số giải thích vì sao chỉ ghi acquisition21 triệu để đưa NBV về84 triệu là cách bù không đầy đủ: APC/accumulated depreciation và lãi/clearing vẫn không đúng lịch sử.

### 14.2. Ảnh hưởng ngược cần kiểm chứng

Một cách biểu diễn kinh tế của reversal:

| Đối tượng | Nợ (VND) | Có (VND) |
|---|---:|---:|
| APC phục hồi | 30.000.000 | 0 |
| Lãi bị hủy | 3.000.000 | 0 |
| Accumulated depreciation phục hồi | 0 | 9.000.000 |
| Clearing bị hủy | 0 | 24.000.000 |

Tùy cấu hình, màn hình có thể thể hiện bằng posting ngược hoặc negative posting. Bảng chỉ thể hiện tác động mong đợi. Phải dùng chức năng reversal và liên kết chứng từ thật, không tự nhập các dòng này để giả lập việc đảo.

### 14.3. Kết quả sau reversal trong điều kiện nhánh

| Chỉ tiêu | Kỳ vọng |
|---|---:|
| APC | 120.000.000 |
| Accumulated depreciation | 36.000.000 |
| NBV | 84.000.000 |
| Clearing thuần của cặp retirement/reversal | 0 |
| Lãi thuần của cặp | 0 |
| Customer invoice/tiền thu | Không có theo dữ kiện |
| Lịch sử | Giữ cả gốc và reversal, có liên kết |

Không kết luận “không có net effect nên có thể xóa hai chứng từ”. Dấu vết gốc/đảo giúp giải thích sai sót và ngăn thực hiện lại cùng nghiệp vụ.

Sau reversal, kiểm tra planned depreciation và các trạng thái của asset, không chỉ ba số giá trị. Nếu có transaction tiếp theo hoặc ngày đảo khác, kỳ vọng cần được lập lại theo ảnh hưởng thực tế.

## 15. Khấu hao đã posted cần cách điều chỉnh riêng

### 15.1. Không đảo tùy ý một depreciation document

Depreciation posting run là một quy trình định kỳ với planned/posted values. Không áp cách reversal acquisition/retirement lên một dòng expense do run tạo rồi coi toàn bộ AA đã được sửa.

SAP có KBA về posted depreciation không được reversal theo cách thông thường trong FI-AA và cần phương pháp correction phù hợp. Public Edition FAQ cũng nêu hạn chế đảo depreciation postings trong ngữ cảnh thay đổi account determination. [SAP KBA 3333895 – Posted Depreciation Cannot Be Reversed](https://userapps.support.sap.com/sap/support/knowledge/en/3333895), [SAP Help – Asset Accounting FAQ](https://help.sap.com/docs/SAP_S4HANA_CLOUD/3e5fcf2c768746049b5627bd5a42f720/cb476007e11c4221b22d87b80ed18c6d.html)

Không thay depreciation key thành một giá trị “không khấu hao” như một mẹo chung để xóa số đã post. Trước hết xác định nguyên nhân, phạm vi năm/kỳ và cách điều chỉnh được hỗ trợ cho hệ thống.

### 15.2. Cách phân tích một số tiền khấu hao sai

| Nhóm nguyên nhân | Dữ liệu cần đọc | Mục tiêu sửa |
|---|---|---|
| Sai useful life/key/profile | Điều khoản theo từng phạm vi và thời gian hiệu lực | Tính lại giá trị phù hợp |
| Sai ngày/period control | Asset value date, start date và quy tắc kỳ | Đúng khoảng tính |
| Thiếu/sai acquisition hoặc retirement | Chứng từ nguồn và asset transactions | Sửa nghiệp vụ gốc và tác động kéo theo |
| Sai cost center | Time interval và derivation | Đúng nơi chịu phí |
| Sai G/L | Account determination và dữ liệu tài khoản | Đúng tài khoản, theo ràng buộc sau posting |
| Nhầm planned/posted hoặc kỳ báo cáo | Job, ledger, currency, bộ lọc và thời điểm | So cùng đại lượng |

Trong một tình huống điều khoản được sửa hợp lệ, có thể cần recalculation rồi posting phần chênh theo phương pháp hệ thống. Cách điều chỉnh này khác việc xóa chứng từ depreciation cũ khỏi lịch sử.

Nếu phát sinh write-up hoặc manual value correction, phải có bản chất nghiệp vụ và cấu hình phù hợp. Không dùng chúng để che một lỗi chưa được xác định.

### 15.3. Re-run và lỗi từng phần

Một job có thể có lỗi cho một số tài sản hoặc một phạm vi ledger. Trước khi chạy lại, đọc log và chứng từ đã tạo; không ghi bút toán khấu hao thủ công toàn bộ một lần nữa vì trạng thái tổng không xanh.

Khi chạy lại trong ca D, xác nhận mức tăng thêm và số dư cuối sau khi hệ thống xử lý phần còn thiếu. Không dùng số lượng job để suy ra số lần chi phí phải xuất hiện.

## 16. Đối chiếu báo cáo trước và sau nghiệp vụ

### 16.1. Các báo cáo trả lời những câu hỏi khác nhau

| Nguồn xem | Câu hỏi |
|---|---|
| Asset master/time intervals | Đúng đối tượng, class và phân bổ theo ngày chưa? |
| Asset value display | APC, accumulated depreciation và NBV thay đổi thế nào theo phạm vi? |
| Asset transactions/history sheet | Biến động được phân loại acquisition, transfer, retirement hay reversal ra sao? |
| Depreciation log/list | Planned/posted, kỳ và lỗi tính/ghi sổ thế nào? |
| Journal entry/G/L | Tài khoản và đối ứng thực sự là gì? |
| AR/AP và clearing | Có công nợ hoặc payment liên quan cần xử lý riêng không? |

Một tổng G/L bằng trước transfer không chứng minh không có biến động giữa asset. Một asset về 0 không chứng minh đã ghi đủ doanh thu/customer invoice. Một NBV trở lại 84 triệu sau correction không chứng minh nguồn sai đã được reversal.

### 16.2. Cùng thời điểm, phạm vi và currency

Ghi bộ lọc company code, asset, year/period, ledger/valuation, currency và loại value. Nếu một phía xem cuối06 còn phía kia đã post07, chênh2 triệu LOCAL trong ca D có thể chỉ là lệch mốc.

Không so NBV kế hoạch cuối năm với posted NBV hiện tại rồi sửa useful life vì số khác nhau. Không cộng LOCAL/GROUP để làm một tổng tài sản.

Khi thay đổi xảy ra giữa kỳ, kiểm tra ngày và cách xác định kỳ của từng nghiệp vụ. Asset value date và period control ảnh hưởng khấu hao/giá trị tại retirement, nên không chỉ dùng posting date để dự đoán kết quả. [SAP Help – Dates in Asset Accounting](https://help.sap.com/docs/SAP_S4HANA_CLOUD/3e5fcf2c768746049b5627bd5a42f720/9736dd51e2193946e10000000a44538d.html)

### 16.3. Tiêu chí không chỉ là “số dư khớp”

Với mỗi ca, cần có:

- Đúng bản chất nghiệp vụ và đối tượng.
- Đúng phần giá trị APC/depreciation/NBV.
- Đúng tài khoản/đối tượng tổ chức trong phạm vi.
- Đúng ledger, tiền tệ, kỳ và ngày.
- Đúng liên kết gốc/đích hoặc gốc/đảo.
- Đủ phần AR/AP/clearing liên quan.
- Lịch sử và trạng thái sau xử lý có thể giải thích.

Nếu còn một phần chưa xác nhận, ghi rõ “chưa đủ bằng chứng”, không suy từ tổng đúng thành toàn bộ quy trình đúng.

## 17. Kịch bản thực hành và lưu bằng chứng

Các bảng sau là kỳ vọng học tập. Chỉ điền thực tế sau khi chạy trong sandbox được phép; nếu chỉ đọc tài liệu, giữ kết luận “đã xác định kỳ vọng”.

| Mã thử | Nhánh | Kỳ vọng chính | Thực tế |
|---|---|---|---|
| TR-01 | T1 full transfer | Nguồn0; đích APC 120/AD36/NBV 84 triệu LOCAL | Chưa thực hiện |
| TR-02 | T2 transfer 25% | Đích30/9/21; nguồn 90/27/63 triệu LOCAL | Chưa thực hiện |
| DP-01 | D tháng 07 | LOCAL thêm 2, GROUP thêm 2,5 triệu | Chưa thực hiện |
| DP-02 | D chạy lại không có thay đổi | Không tăng lại toàn bộ mức tháng; giải thích log và phần chênh nếu có | Chưa thực hiện |
| RT-01 | S1 full sale90 | LOCAL APC/AD/NBV còn 0, lãi 6 triệu | Chưa thực hiện |
| RT-02 | S2 no revenue | Giá trị còn0, loss 84 triệu LOCAL | Chưa thực hiện |
| RT-03 | S3 sale 25%, revenue 24 | Giá trị còn 90/27/63, lãi 3 triệu LOCAL | Chưa thực hiện |
| RV-01 | R đảo partial retirement nhầm | Khôi phục 120/36/84, clearing và gain net0 | Chưa thực hiện |
| RV-02 | Nguồn tích hợp giả lập | Xác định đúng chứng từ/cách sửa, đủ AR/AP/MM liên quan | Chưa thực hiện |
| RP-01 | So định giá | LOCAL/GROUP có giải thích riêng, không cộng trùng | Chưa thực hiện |

Trong ma trận, AD là viết tắt accumulated depreciation, các cụm ba số theo thứ tự APC/AD/NBV. Khi lập biên bản thật nên dùng tên cột đầy đủ để người khác không đọc nhầm.

Mẫu thông tin tối thiểu:

> **Mã nhánh và môi trường:**  
> **Edition/release, app/giao dịch:**  
> **Company code và asset nguồn/đích:**  
> **Ledger, accounting principle, area/valuation view, currency:**  
> **Snapshot trước nghiệp vụ:**  
> **Đầu vào, ngày và phê duyệt:**  
> **Simulation/test run và log:**  
> **Chứng từ đã post, liên kết nguồn hoặc reversal:**  
> **Snapshot sau nghiệp vụ:**  
> **AR/AP/clearing liên quan:**  
> **Kỳ vọng, thực tế và kết luận từng tiêu chí.**

Đặt lại dữ liệu hoặc dùng asset riêng giữa các nhánh. Không chạy transfer, sale rồi scrapping trên cùng tài sản và dùng bộ giá trị gốc cho mọi bước. Nếu muốn kiểm thử chuỗi nối tiếp, phải tính trạng thái mới trước từng nghiệp vụ và ghi nó thành ca khác.

## 18. Bài tập tự kiểm chứng

Các bài độc lập, dùng bộ giá trị gốc LOCAL của bài trừ khi nêu khác.

### Bài 1 — NBV đúng nhưng thành phần sai

T1 yêu cầu transfer toàn bộ theo giá lịch sử từ nguồn sang receiver. Sau post, receiver có APC 100 triệu, accumulated depreciation 16 triệu, NBV 84 triệu; nguồn về 0.

1. Tổng NBV đúng đã đủ kết luận đạt T1 chưa?
2. APC và accumulated depreciation của receiver cần là bao nhiêu?
3. Cần kiểm tra phương pháp và phạm vi nào trước khi gọi đó là lỗi hệ thống?

### Bài 2 — Khấu hao và hai lần chạy

Tháng07 đã post LOCAL 2 triệu từ dữ liệu gốc. Không có thay đổi nào sau đó. Một người cho rằng chạy lần hai phải post thêm 2 triệu để xác nhận run hoạt động.

1. Accumulated depreciation và NBV sau lần đầu là bao nhiêu?
2. Nếu ghi thêm 2 triệu không có căn cứ, hai số đó sẽ sai thành bao nhiêu?
3. Cần đọc bằng chứng nào để kiểm tra re-run?

### Bài 3 — Bán một phần

S3 bán 25% giá 24 triệu.

1. APC, accumulated depreciation và NBV bị loại bao nhiêu?
2. Lãi/lỗ là bao nhiêu?
3. Asset còn NBV bao nhiêu?
4. Nhập quantity có tự quyết định đúng tỷ lệ 25% trong F7107 không?

### Bài 4 — Retirement với revenue chưa có AR

Người dùng thực hiện retirement có doanh thu 90 triệu qua app không tích hợp AR. Asset về 0, lãi LOCAL6 triệu; chưa tạo customer invoice riêng và chưa nhận tiền.

1. Đã đủ chứng minh có phải thu khách hàng90 triệu chưa?
2. Khoản đối ứng có thể đang ở đâu theo nhánh clearing của bài?
3. Cần làm gì để hoàn tất đối chiếu bán?
4. Có được báo “đã thu 90 triệu” không?

### Bài 5 — Đảo nhầm và khấu hao định kỳ

Một partial retirement nhầm của nhánh R cần hủy. Một depreciation posting run khác cũng có số sai.

1. Có thể dùng cùng giả định “chọn journal entry và Reverse” cho cả hai không?
2. Với R không có nghiệp vụ tiếp theo, giá trị sau reversal kỳ vọng là gì?
3. Với depreciation sai, cần phân tích những lớp dữ liệu nào?
4. Vì sao một G/L entry ngược chưa chứng minh AA đã được sửa?

## 19. Gợi ý đối chiếu

### Bài 1

Chưa đạt mục tiêu T1 đã xác nhận bảo toàn lịch sử. Receiver cần **APC 120 triệu, accumulated depreciation 36 triệu và NBV 84 triệu**.

Kiểm tra transfer method/variant thực tế, source values, receiver values, ledger/currency, ngày và các transaction xen giữa. Nếu thực tế dùng phương pháp khác với giả định T1, cần giải thích và lập lại kỳ vọng; không chỉ nhìn NBV rồi bỏ qua khác biệt.

### Bài 2

Sau lần đầu: accumulated depreciation **38 triệu**, NBV **82 triệu**. Nếu post thêm 2 triệu không có căn cứ, chúng thành **40 triệu** và **80 triệu**, trong khi kế hoạch ca không thay đổi.

Đọc job parameters, trạng thái, log, planned/posted values, chứng từ đã tạo và phần tăng thêm của lần chạy. Số lần job chạy không phải số lần được phép nhân chi phí.

### Bài 3

Bị loại: APC **30 triệu**, accumulated depreciation **9 triệu**, NBV **21 triệu**. Giá bán24 triệu nên **lãi 3 triệu**. Asset còn **NBV 63 triệu**.

Trong F7107 được mô tả, quantity nhập thêm không tự quyết định retirement percentage. Phải chọn đúng partial type và giá trị/tỷ lệ, đồng thời đối chiếu hiện vật nếu quản lý quantity.

### Bài 4

Chưa đủ bằng chứng AR. Trong nhánh này, đối ứng có thể là clearing bán tài sản **90 triệu**, không phải customer line.

Cần nối retirement với customer invoice riêng theo thiết kế, đối chiếu clearing và theo dõi receipt nếu có. Chưa nhận tiền nên không được báo đã thu 90 triệu; retirement và lãi 6 triệu không tự là dòng tiền.

### Bài 5

Không áp một quy tắc chung. R cần reversal đúng nguồn và điều kiện. Depreciation đã posted cần phương pháp điều chỉnh theo quy trình và phiên bản, không coi như một AA transaction thông thường có thể đảo tùy ý.

Với R đã cô lập, sau reversal mong đợi **APC 120 triệu, accumulated depreciation 36 triệu, NBV 84 triệu**, clearing/gain thuần của cặp bằng 0 và giữ liên kết gốc/đảo.

Với depreciation, kiểm tra điều khoản, useful life, ngày/period control, transaction nguồn, account assignment, G/L, phạm vi kỳ/ledger và planned/posted. Một G/L entry ngược có thể chỉ bù sổ cái trong khi asset values, lịch sử hoặc giá trị kế hoạch vẫn sai.

Khi báo kết quả thực hành, nêu rõ nghiệp vụ nào đã được kiểm chứng, số liệu thuộc phạm vi nào và phần nào còn cần đối chiếu. Một kết luận có thể truy vết từ master tới transaction, journal entry và đối tượng liên quan sẽ hữu ích hơn một thông báo “đã post thành công”.
