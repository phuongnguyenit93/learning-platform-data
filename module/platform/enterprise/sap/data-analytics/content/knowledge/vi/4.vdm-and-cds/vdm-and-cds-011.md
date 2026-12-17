# Lập hồ sơ nguồn CDS đủ để nhóm phát triển triển khai

> **Trọng tâm bài học:** lập một hồ sơ nguồn CDS để người phát triển có thể hiện thực đúng hạt dữ liệu, mapping, quyền và cơ chế cập nhật mà không tự đoán quy tắc nghiệp vụ. **Nguyên tắc cốt lõi:** mỗi quyết định phải gắn với đúng môi trường, bằng chứng nguồn và kết quả đối chiếu từ chứng từ tới dòng đích; tên view và một tổng tiền khớp chưa đủ để nghiệm thu.

## Mục tiêu học tập

1. Phân biệt nguồn tồn tại, nguồn phù hợp đường sử dụng và nguồn đã được kiểm chứng bằng danh tính dự kiến.
2. Thiết kế contract nguồn gồm hạt, khóa đầy đủ, mapping, bộ lọc, ngữ nghĩa tiền và thời gian.
3. Tính và đối chiếu tập dòng, số khóa và tổng tiền theo từng công ty/mã tiền từ fixture chứng từ.
4. Xây dựng tiêu chí nghiệm thu cho quyền, join text, tải lại, dữ liệu lỗi và snapshot thất bại.
5. Viết quyết định bàn giao có phạm vi triển khai, chủ xử lý và điều kiện chặn production rõ ràng.

## 1. Hồ sơ nguồn là hợp đồng triển khai, không phải danh sách tên view

Một yêu cầu như “lấy doanh thu từ CDS, lọc theo công ty rồi đưa lên SAP Analytics Cloud” chưa đủ để phát triển. Nó chưa xác định một dòng đại diện cho điều gì, tiền đang mang dấu nào, tài khoản nào tạo thành doanh thu, nguồn có dùng được qua đường kết nối đã chọn hay không, và bằng chứng nào chứng minh con số cuối cùng đúng.

Trong bài này, **hồ sơ nguồn CDS** là tập quyết định có thể kiểm chứng nối yêu cầu nghiệp vụ với một giao diện dữ liệu xác định. Người phát triển phải biết cần xây gì; người kiểm thử phải tự tính được kết quả; người vận hành phải biết báo cáo đang phản ánh mốc dữ liệu nào. Tên view chỉ là một thành phần của hợp đồng đó.

Phạm vi là sản phẩm dữ liệu phân tích từ chứng từ SAP. Hồ sơ có thể phục vụ truy vấn phân tích nhúng, mô hình trong SAP Datasphere/BW/4HANA hoặc lớp tiêu thụ của SAP Analytics Cloud. Không mặc định rằng một CDS view phù hợp đồng thời với mọi đường sử dụng, và không coi một đối tượng hiện diện trong một sản phẩm dữ liệu SAP Business Data Cloud là bằng chứng tự động cho phép dùng mọi view nền của nó.

### 1.1. Người nhận cần quyết định được gì?

Sau khi đọc hồ sơ, nhóm phát triển cần trả lời mà không phải tự đoán:

- Nguồn nào được chọn, ở hệ thống và phiên bản nào, với mục đích sử dụng nào?
- Hạt dữ liệu, khóa kỹ thuật và khóa nghiệp vụ khác nhau ra sao?
- Mỗi trường đích lấy từ đâu, chuyển đổi thế nào và có ngữ nghĩa tiền tệ/đơn vị gì?
- Bộ lọc nào là quy tắc cố định, bộ lọc nào người dùng thay đổi được?
- Quyền dữ liệu được thực thi tại đâu, cho danh tính nào?
- Đọc trực tiếp, tải toàn bộ hay tải thay đổi; xử lý thay đổi và xóa như thế nào?
- Khi nào một phiên bản được coi là triển khai đúng, và khi nào phải dừng phát hành?

### 1.2. Ba mức “sẵn sàng” không được đánh đồng

| Mức | Có thể làm gì? | Chưa được suy ra |
|---|---|---|
| Đủ yêu cầu nghiệp vụ | Đánh giá giải pháp, ước lượng công việc | Nguồn đã có khả năng kỹ thuật và quyền truy cập |
| Đủ triển khai trên môi trường đã chỉ định | Phát triển theo mapping, contract và fixture đã chốt | Đã được phép phát hành lên production |
| Đủ phát hành | Có bằng chứng kỹ thuật, nghiệp vụ, bảo mật và vận hành cho đúng phiên bản | Các phiên bản tương lai sẽ không cần kiểm thử lại |

Một hồ sơ tốt có thể ghi rõ “đủ triển khai sandbox, chặn production vì chưa kiểm chứng đường trích xuất”. Điều đó chính xác hơn một chữ “Approved” không nói được phê duyệt điều gì. Tuy nhiên, nếu thiếu nguồn hoặc thiếu khóa ở chính môi trường triển khai thì không được ghi “đủ triển khai”.

## 2. Khung hồ sơ tối thiểu có thể bàn giao

Hãy xem hồ sơ như một bản hợp đồng có phiên bản. Tách bằng chứng về sản phẩm SAP khỏi quyết định riêng của dự án và khỏi dữ liệu giả lập để học tập.

| Phần | Nội dung phải chốt | Bằng chứng người nhận cần thấy |
|---|---|---|
| Nhận diện | Mã hồ sơ, chủ sở hữu, phiên bản, môi trường, phạm vi triển khai | Trạng thái phê duyệt và người chịu trách nhiệm |
| Câu hỏi nghiệp vụ | Chỉ tiêu, người dùng, quyết định cần hỗ trợ | Công thức và phạm vi chứng từ |
| Nguồn và khả năng sử dụng | Tên CDS entity, loại đối tượng, release/API state, capability, đường tiêu thụ | Metadata của đúng hệ thống/release và tài liệu tương ứng |
| Hạt và khóa | Một dòng là gì; đầy đủ thành phần khóa; quy tắc duy nhất | Kiểm tra trùng, trường hợp cùng số chứng từ ở công ty khác |
| Mapping | Nguồn, đích, kiểu, độ dài, NULL, chuyển đổi, đơn vị, dấu | Bảng mapping và ví dụ trước/sau |
| Quan hệ | Join/association, khóa nối, ngôn ngữ, thời gian hiệu lực, cardinality | So sánh số dòng và số tiền trước/sau nối |
| Phạm vi và thời gian | Bộ lọc, tham số, trục ngày, kỳ tài chính, mốc dữ liệu | Ca sát biên ngày, kỳ và dữ liệu đến muộn |
| Bảo mật | Danh tính gọi, quyền nguồn, quyền đích, dữ liệu bị hạn chế | Ca được phép và bị từ chối bằng danh tính thực tế |
| Cập nhật | Full/delta/federation; thay đổi, xóa, tải lại, thất bại | Nhật ký chạy và kết quả đối chiếu của từng cơ chế |
| Nghiệm thu | Fixture, kết quả kỳ vọng, dung sai, tiêu chí dừng | Chứng từ → dòng nguồn → phép tính → dòng kết quả |
| Vận hành và thay đổi | SLA, giám sát, người xử lý, tương thích, rollback | Cảnh báo và phương án khôi phục có kiểm soát |

Không cần biến hồ sơ thành một tài liệu dài không ai sử dụng. Có thể liên kết tới đặc tả quyền hay quy trình vận hành đã tồn tại, nhưng phải ghi đúng phiên bản liên kết và điều khoản nào được sử dụng. Một đường dẫn chung tới trang chủ tài liệu không thay cho quyết định.

## 3. Ghi đúng danh tính và khả năng của nguồn CDS

### 3.1. Chốt môi trường trước khi ghi tên nguồn

Tên kỹ thuật cần gắn với hệ thống, client/tenant khi có liên quan, edition, release và mức cập nhật. Lưu thêm ngày kiểm chứng metadata. Chụp ảnh tên view mà không có các ngữ cảnh này khiến người nhận không biết nó có tương ứng với môi trường triển khai hay không.

Với CDS view entity và CDS view kiểu DDIC cũ, các đối tượng được tạo ra và cách nhận diện không hoàn toàn giống nhau. Không bắt buộc một SQL view name kiểu cũ cho mọi view entity. Trong hồ sơ phải ghi tên entity mà giao diện tiêu thụ thực sự yêu cầu; nếu bộ kết nối dùng một định danh khác thì ghi thêm mapping giữa hai định danh, không dùng chúng thay thế tùy ý.

### 3.2. Tách bốn câu hỏi dễ bị trộn lẫn

1. **Có tồn tại không?** Tìm thấy đối tượng trong hệ thống chỉ trả lời câu hỏi này.
2. **Được hỗ trợ cho cách dùng nào?** Kiểm tra trạng thái phát hành, hợp đồng phù hợp và khả năng hỗ trợ.
3. **Có chức năng cần thiết không?** Chẳng hạn trường cần dùng, tham số, full/delta, khóa và giới hạn nguồn.
4. **Danh tính dự kiến có gọi được không?** Quyền và cấu hình kết nối vẫn phải được kiểm chứng riêng.

SAP mô tả các mục đích dùng khác nhau qua supported capabilities. Hồ sơ nên ghi giá trị thực tế tìm được cùng diễn giải theo nhu cầu, thay vì suy từ tiền tố `I_` hoặc `C_`. Khả năng làm nguồn trích xuất và khả năng làm analytical query là hai câu hỏi khác nhau. [SAP Help: Supported Capabilities for CDS Views](https://help.sap.com/docs/SAP_S4HANA_ON-PREMISE/ee6ff9b281d8448f96b4fe6c89f2bdc8/6a6ff32b25dd473080e6aeddbefecfca.html?locale=en-US&state=PRODUCTION&version=2025.002).

Trạng thái Released cũng phải gắn với mục đích được phát hành. Hợp đồng C1 liên quan sử dụng nội bộ hệ thống; không tự chuyển nó thành cam kết một remote API phổ quát. Kiểm tra riêng việc dùng qua key user tools hay cloud development theo phạm vi nguồn và release. [SAP Help: Released APIs](https://help.sap.com/docs/abap-cloud/abap-development-tools-user-guide/released-apis?locale=en-us).

### 3.3. Trích xuất không đồng nghĩa với truy vấn đang chạy được

Nếu thiết kế cần tải vào kho dữ liệu, hồ sơ phải chỉ ra đường kết nối cụ thể và các điều kiện của nó. Việc preview được một CDS bằng một công cụ không chứng minh nguồn có thể trích xuất theo cơ chế dự án đã chọn.

Ví dụ, tài liệu kết nối SAP S/4HANA On-Premise của SAP Datasphere phân biệt những lựa chọn cho remote tables và replication. Khi sử dụng ngữ cảnh `ABAP_CDS`, điều kiện extraction-enabled là một nội dung cần kiểm tra; không được bỏ qua điều kiện release, kết nối hay phiên bản hệ thống. [SAP Help: SAP S/4HANA On-Premise Connections](https://help.sap.com/docs/SAP_DATASPHERE/be5967d099974c69b77f4549425ca4c0/a49a1e3cc50f4af89711d8306bdd8f26.html?q=data+preview).

Kết luận trong hồ sơ nên cụ thể như sau:

> Nguồn được kiểm chứng cho tải toàn bộ qua đường kết nối X tại môi trường Y. Chưa có bằng chứng hỗ trợ delta qua đường đó; thiết kế phiên bản này không sử dụng delta.

Đừng viết “có trường LastChangedAt nên hỗ trợ delta”. Một timestamp có thể giúp thiết kế lọc nhưng chưa chứng minh cách bắt xóa, độ chính xác thời gian, thứ tự thay đổi, đồng bộ khởi tạo và tính đầy đủ khi chạy lại.

### 3.4. Ví dụ cảnh báo từ nguồn SAP chuẩn

`I_GLAccountLineItemRawData` là ví dụ thực tế đáng đọc khi lập hồ sơ nguồn FI. Tài liệu nguồn nêu đặc điểm trích xuất và lưu ý riêng cho extension ledger; đồng thời có cả bút toán chuyển số dư. Vì vậy, không lấy tên “line item” làm bằng chứng rằng nguồn đã trùng hoàn toàn với chỉ tiêu phát sinh doanh thu trong kỳ. Phải kiểm tra ledger và phạm vi phát sinh trước khi cộng số. Đây chỉ là minh họa cách đọc tài liệu nguồn, không phải chỉ định dùng view này cho mọi bài toán FI. [SAP Help: G/L Account Line Item - Raw Data](https://help.sap.com/docs/SAP_S4HANA_CLOUD/c0c54048d35849128be8e872df5bea6d/7fe239a3f2214e2cb36e90d453eee6d3.html).

## 4. Chốt hạt, khóa và ngữ nghĩa trước mapping giao diện

### 4.1. Một câu mô tả hạt có thể kiểm thử

“Dữ liệu chi tiết chứng từ” vẫn quá mơ hồ. Với bài toán dòng sổ cái, hãy viết rõ:

> Một dòng hợp đồng nguồn tương ứng một dòng sổ cái trong một hệ thống nguồn, một sổ, một công ty, một năm tài chính và một số chứng từ kế toán.

Nếu nguồn có nhiều loại tiền tệ biểu diễn theo nhiều dòng, khóa còn phải phản ánh chiều đó. Nếu các loại tiền tệ nằm ở nhiều cột, mỗi cột phải có trường mã tiền đi kèm. Không tự bỏ một chiều khóa vì dashboard chưa hiển thị nó.

Khóa nghiệp vụ giúp người dùng tìm lại chứng từ; khóa kỹ thuật giúp hệ thống phân biệt và cập nhật dòng. Chúng có thể trùng một phần nhưng không được đồng nhất bằng giả định. Khi tích hợp nhiều hệ thống, thêm nhận diện hệ thống nguồn vào hợp đồng đích để hai hệ thống không đè dữ liệu của nhau.

### 4.2. Kiểm tra khóa bằng dữ liệu và bằng định nghĩa

Đọc metadata là cần thiết nhưng chưa đủ. Với mẫu dữ liệu phù hợp, kiểm tra:

- Có thành phần khóa rỗng hay không?
- Số dòng có bằng số tổ hợp khóa phân biệt không?
- Có cùng số chứng từ ở hai công ty hoặc hai năm tài chính không?
- Thêm text, phân cấp hoặc association có làm số dòng tăng không?
- Một dòng có giữ cùng khóa khi chỉ thay thuộc tính được phép thay không?

Khai báo cardinality phải phản ánh dữ liệu và điều kiện nối, không phải là cách “yêu cầu cơ sở dữ liệu tự chọn một dòng”. Chỉ ghi `to-one` vì mong muốn kết quả không nhân dòng là một lỗi thiết kế. [SAP Help: CDS View Entity, cardinality](https://help.sap.com/docs/abap-cloud/abap-keywords-standard-abap/ABENCDS_CARDINALITY_V2.html).

### 4.3. Mỗi số tiền phải có ý nghĩa đủ dùng

Ghi đồng thời:

- Nó là tiền chứng từ, tiền công ty hay tiền báo cáo?
- Trường nào chứa mã tiền?
- Dấu đã thể hiện nợ/có hay cần chuyển đổi theo quy tắc nghiệp vụ?
- Tổng hợp được theo những chiều nào?
- Có phải số dư, phát sinh hay giá trị tại một thời điểm?
- Quy đổi ở đâu; loại tỷ giá, ngày và quy tắc làm tròn do ai quyết định?

ABAP CDS có ngữ nghĩa liên kết amount với currency key. Hồ sơ phải bảo toàn liên kết này qua projection và mapping; một nhãn “VND” trên biểu đồ không thay thế được hợp đồng dữ liệu. [SAP Help: ABAP CDS - Amount Fields](https://help.sap.com/docs/abap-cloud/abap-keyword/ABENCDS_AMOUNT_FIELD.html).

## 5. Ví dụ hoàn chỉnh: hồ sơ nguồn phát sinh doanh thu thuần

### 5.1. Phân biệt dữ kiện giả lập với sự thật sản phẩm

Toàn bộ tổ chức, đối tượng có tiền tố `LP`, tên người dùng, chứng từ và mốc giờ trong ví dụ sau là **dữ liệu học tập tự thiết kế**. `LP_GL_ITEM_V1` là giao diện nguồn fixture, không phải CDS chuẩn do SAP phát hành. `ZI_LP_RevenueSource` là tên thiết kế của nhóm giả lập, không khẳng định tồn tại trên hệ thống của người học.

Ví dụ cung cấp hợp đồng đủ để hiện thực và kiểm thử trên sandbox có fixture này. Khi áp dụng thực tế, phải lập bằng chứng nguồn thật cho đúng hệ thống và đường dùng; không được sao chép các xác nhận sandbox thành xác nhận production. Phần “nguồn SAP chuẩn” ở trên minh họa cách kiểm tra nguồn, không được lẫn vào danh tính fixture dưới đây.

### 5.2. Trang nhận diện hồ sơ

| Thuộc tính | Quyết định của tình huống học tập |
|---|---|
| Mã và phiên bản | `LP-REV-SRC`, phiên bản `1.0` |
| Môi trường được phép triển khai | Sandbox bài học, dataset `LP_GL_ITEM_V1` |
| Đầu ra cần xây | Giao diện dòng `ZI_LP_RevenueSource`; bảng dữ liệu đích giữ chi tiết và metadata lần tải |
| Câu hỏi nghiệp vụ | Phát sinh doanh thu thuần của từng công ty trong tháng 11/2026 là bao nhiêu; dòng nào tạo thành tổng? |
| Người xác nhận nghiệp vụ | Vai trò Chủ chỉ tiêu tài chính |
| Người xác nhận kỹ thuật | Vai trò Chủ nguồn CDS và người phát triển mô hình đích |
| Người xác nhận quyền | Vai trò Quản trị bảo mật dữ liệu |
| Đường dùng phiên bản 1 | Tải toàn bộ phạm vi hợp đồng, thay thế snapshot thành công; không delta |
| Trạng thái | Đủ triển khai sandbox theo fixture; không phải phê duyệt nguồn production |
| Ngoài phạm vi | Số dư đầu kỳ/cuối kỳ, hợp nhất tập đoàn, extension ledger, quy đổi tiền tệ và dự báo |

### 5.3. Hợp đồng nghiệp vụ

- Chỉ nhận `SourceSystem = LP1`, `Ledger = 0L`.
- Kỳ báo cáo của ví dụ là tháng lịch theo `PostingDate`, từ `2026-11-01` đến trước `2026-12-01`. Không suy tháng báo cáo từ số chứng từ hoặc ngày nhập hệ thống.
- Chỉ nhận dòng `PostingStatus = POSTED` và tài khoản `GLAccount = 511000`.
- Chỉ tiêu là **phát sinh doanh thu thuần**, không phải số dư tài khoản. `SignedRevenueAmount = - AmountInCompanyCodeCurrency` vì fixture quy định doanh thu có là số âm, hoàn/giảm doanh thu là số dương.
- Không đảo dấu thêm theo `DebitCreditCode`; số tiền fixture đã mang dấu. Nếu nguồn thật khác quy ước này, đó là thay đổi mapping cần kiểm thử riêng.
- Không xóa cặp bút toán gốc và đảo chỉ vì thấy có đảo. Các dòng hợp lệ cùng phạm vi phải cùng tham gia để phản ánh tác động ròng của kỳ.
- Tổng hợp theo ít nhất `CompanyCode` và `CompanyCodeCurrency`. Không cộng USD với VND thành một tổng số tiền.
- Phạm vi nguồn sandbox gồm công ty `1000` và `2000`; quyền người dùng tiêu thụ có thể hẹp hơn.

### 5.4. Hạt và khóa của giao diện fixture

Một dòng có khóa gồm sáu trường:

```text
SourceSystem + Ledger + CompanyCode + FiscalYear
+ AccountingDocument + LedgerGLLineItem
```

`FiscalYear` dùng giá trị nguồn, không tự lấy năm của `PostingDate`; thiết kế phải vẫn đúng nếu sau này công ty sử dụng lịch tài chính khác năm dương lịch. Dòng đích giữ đủ khóa này, kể cả khi báo cáo chỉ hiển thị công ty và tổng tiền.

Trong fixture, số chứng từ `900001` xuất hiện ở hai công ty. Đây là hai chứng từ hợp lệ, không phải bản ghi trùng. Dòng của ledger `2L` cũng không được dùng để cập nhật đè lên dòng `0L` chỉ vì các thành phần còn lại giống nhau.

### 5.5. Data dictionary và mapping hoàn chỉnh

Bảng sau là định nghĩa của **giao diện fixture LP**, không phải bản sao field list của một CDS SAP chuẩn. Chuỗi dạng số phải được giữ như chuỗi để không mất số không đầu.

| Trường nguồn fixture | Kiểu hợp đồng | Trường đích | Quy tắc |
|---|---|---|---|
| `SourceSystem` | CHAR(3), bắt buộc | `SourceSystem` | Giữ nguyên; thành phần khóa |
| `Ledger` | CHAR(2), bắt buộc | `Ledger` | Giữ nguyên; lọc `0L`; thành phần khóa |
| `CompanyCode` | CHAR(4), bắt buộc | `CompanyCode` | Giữ nguyên; thành phần khóa và phạm vi quyền |
| `FiscalYear` | NUMC(4), bắt buộc | `FiscalYear` | Giữ nguyên; thành phần khóa |
| `AccountingDocument` | CHAR(10), bắt buộc | `AccountingDocument` | Giữ nguyên; thành phần khóa, không ép số |
| `LedgerGLLineItem` | CHAR(6), bắt buộc | `LedgerGLLineItem` | Giữ nguyên; thành phần khóa |
| `PostingDate` | DATE, bắt buộc | `PostingDate` | Lọc theo khoảng nửa kín đã chốt |
| `GLAccount` | CHAR(6), bắt buộc | `GLAccount` | Chỉ nhận `511000`; giữ để truy vết |
| `PostingStatus` | CHAR(6), bắt buộc | `PostingStatus` | Chỉ nhận `POSTED` |
| `AmountInCompanyCodeCurrency` | DECIMAL(23,2), bắt buộc | `SourceSignedAmount` | Giữ nguyên cả dấu; không dùng kiểu số thực nhị phân |
| `CompanyCodeCurrency` | CHAR(3), bắt buộc | `CompanyCodeCurrency` | Giữ nguyên mã tiền và liên kết với amount |
| `AmountInCompanyCodeCurrency` | DECIMAL(23,2) | `SignedRevenueAmount` | Nhân `-1` đúng một lần; cùng mã tiền công ty |
| `ProfitCenter` | CHAR(10), có thể rỗng | `ProfitCenter` | Giữ rỗng; không dùng để loại dòng |
| `LastChangedAt` | TIMESTAMP UTC, bắt buộc trong fixture | `SourceLastChangedAt` | Chỉ dùng kiểm tra và truy vết ở phiên bản 1; không tuyên bố delta |
| Metadata tiến trình tải | Chuỗi mã lần tải | `LoadRunId` | Cùng giá trị cho tất cả dòng của snapshot thành công |
| Metadata tiến trình tải | TIMESTAMP UTC | `SnapshotPublishedAt` | Mốc công bố snapshot; không giả làm thời điểm nghiệp vụ |

Không tự biến `NULL` của số tiền hoặc mã tiền thành 0 hay chuỗi rỗng. Trong phiên bản này, gặp trường bắt buộc không hợp lệ thì lần tải thất bại và không công bố snapshot mới. Metadata lần tải cần ghi nguyên nhân và khóa lỗi trong phạm vi người vận hành được phép xem.

### 5.6. Dữ liệu chứng từ mẫu

Quy ước chung: tất cả dòng có `SourceSystem = LP1`, `FiscalYear = 2026`, dòng chi tiết `000001`, tài khoản `511000`, trạng thái `POSTED`, trừ chỗ ghi khác. `ID` chỉ giúp thảo luận, **không phải khóa đích**. Các số tiền là đơn vị tiền gốc trong cột mã tiền, không phải “nghìn” hay “triệu”.
Trong fixture ban đầu, `ProfitCenter` rỗng và `LastChangedAt = 2026-11-30T23:30:00Z` cho mọi dòng. Đầu vào của lần tải mẫu được cố định tại `2026-12-01T00:00:00Z`; không thay đổi trong lúc đọc. Metadata công bố mẫu là `LoadRunId = LP_INIT_001`, `SnapshotPublishedAt = 2026-12-01T00:05:00Z`. Khi kiểm thử nguồn thật có giao dịch đồng thời, phải xác nhận cơ chế đọc nhất quán hoặc giới hạn nhất quán được chấp nhận; không dùng mốc công bố để khẳng định dữ liệu nguồn đã bị đóng băng.


| ID | Ledger | Công ty | Chứng từ | PostingDate | Tiền công ty | Mã tiền | Khác biệt cần chú ý |
|---|---|---|---|---|---:|---|---|
| R01 | 0L | 1000 | 900001 | 2026-11-03 | -100000000.00 | VND | Doanh thu |
| R02 | 0L | 1000 | 900002 | 2026-11-05 | -60000000.00 | VND | Doanh thu |
| R03 | 0L | 1000 | 900003 | 2026-11-06 | 10000000.00 | VND | Giảm doanh thu |
| R04 | 0L | 1000 | 900004 | 2026-11-07 | -20000000.00 | VND | Bút toán gốc của ca đảo |
| R05 | 0L | 1000 | 900005 | 2026-11-08 | 20000000.00 | VND | Đảo R04; vẫn là một dòng hợp lệ |
| R06 | 0L | 2000 | 900001 | 2026-11-09 | -2000.00 | USD | Cùng số chứng từ với R01 nhưng khác công ty |
| R07 | 0L | 2000 | 900006 | 2026-11-10 | 200.00 | USD | Giảm doanh thu |
| R08 | 0L | 1000 | 900007 | 2026-10-31 | -5000000.00 | VND | Ngoài khoảng ngày |
| R09 | 0L | 1000 | 900008 | 2026-11-11 | -7000000.00 | VND | `PostingStatus = PARKED` |
| R10 | 0L | 1000 | 900009 | 2026-11-12 | -8000000.00 | VND | `GLAccount = 711000` |
| R11 | 2L | 1000 | 900001 | 2026-11-03 | -100000000.00 | VND | Ledger ngoài phạm vi |

R01–R11 là toàn bộ fixture ban đầu. Không suy rằng một chứng từ FI thực tế chỉ có một dòng; bảng chỉ cung cấp các dòng ứng viên liên quan đến hợp đồng nguồn. Phạm vi tài khoản cố ý không bao gồm dòng đối ứng, nên tổng ở đây không phải tổng cân nợ/có của toàn chứng từ.

Kết quả nguồn hợp lệ là R01–R07: **7 dòng, 7 khóa khác nhau**. Kết quả nghiệp vụ:

```text
Công ty 1000, VND:
100000000 + 60000000 - 10000000 + 20000000 - 20000000
= 150000000.00 VND

Công ty 2000, USD:
2000 - 200 = 1800.00 USD
```

Không có kết quả hợp lệ tên “150001800 tiền công ty”. Nếu cần tiền báo cáo chung, phải bổ sung một hợp đồng quy đổi mới. Cũng không được chỉ kiểm tra tổng ròng R04/R05 bằng 0 rồi bỏ mất hai dòng chi tiết: người kiểm toán vẫn cần truy vết cả hai chứng từ.

### 5.7. Logic chọn dữ liệu để đội phát triển hiện thực

Đoạn dưới là **SQL mô tả trên giao diện fixture**, không phải ABAP CDS DDL chạy trực tiếp trên hệ thống SAP. Tham số `FromDate` và `ToDateExclusive` do tiến trình tải truyền, cố định theo phạm vi công bố của phiên bản; người xem báo cáo không được dùng chúng để vượt quyền.

```sql
SELECT
    SourceSystem, Ledger, CompanyCode, FiscalYear,
    AccountingDocument, LedgerGLLineItem,
    PostingDate, GLAccount, PostingStatus,
    AmountInCompanyCodeCurrency AS SourceSignedAmount,
    -AmountInCompanyCodeCurrency AS SignedRevenueAmount,
    CompanyCodeCurrency, ProfitCenter,
    LastChangedAt AS SourceLastChangedAt
FROM LP_GL_ITEM_V1
WHERE SourceSystem = 'LP1'
  AND Ledger = '0L'
  AND CompanyCode IN ('1000', '2000')
  AND PostingDate >= :FromDate
  AND PostingDate < :ToDateExclusive
  AND GLAccount = '511000'
  AND PostingStatus = 'POSTED';
```

Phép tổng hợp để tự đối chiếu:

```sql
SELECT CompanyCode, CompanyCodeCurrency,
       COUNT(*) AS ItemCount,
       SUM(SignedRevenueAmount) AS NetRevenue
FROM AcceptedSourceSnapshot
GROUP BY CompanyCode, CompanyCodeCurrency;
```

`AcceptedSourceSnapshot` biểu thị kết quả đã qua kiểm tra dữ liệu, không phải một CDS chuẩn. Hai câu lệnh chỉ mô tả ngữ nghĩa; việc chọn cú pháp, đối tượng runtime và cơ chế phân quyền phải phù hợp môi trường triển khai thực.

### 5.8. Phiếu bàn giao đầu-cuối của phiên bản sandbox

Phiếu dưới là sản phẩm đầu ra của tình huống học tập, đi cùng mapping và fixture ở trên. Các kết quả là kết quả kỳ vọng đã tính của bộ dữ liệu giả lập, không phải biên bản chạy trên một hệ thống SAP thật.

| Chặng | Đầu vào và quyết định bàn giao | Đầu ra hoặc cổng chấp nhận |
|---|---|---|
| Chốt yêu cầu | `LP-REV-SRC/1.0`, tháng 11/2026, phát sinh doanh thu thuần theo công ty và mã tiền | Không gồm số dư, ledger khác 0L hoặc quy đổi tiền tệ |
| Hiện thực nguồn | `LP_GL_ITEM_V1`, khóa sáu trường, mapping mục 5.5, bộ lọc mục 5.3 | Nhận đúng R01–R07; giữ `SourceSignedAmount` và tính dấu doanh thu một lần |
| Kiểm tra vùng chuẩn bị | Đối chiếu tập khóa, trường bắt buộc và tổng theo mã tiền | 7 dòng/7 khóa; 1000: 5 dòng/150000000.00 VND; 2000: 2 dòng/1800.00 USD |
| Công bố | `LP_INIT_001`, `SnapshotPublishedAt = 2026-12-01T00:05:00Z` | Chuyển cả snapshot sau PASS; giữ metadata cùng một lần tải cho mọi dòng |
| Kiểm chứng tiêu thụ | Dùng lần lượt `LP_U1000`, `LP_U2000`, `LP_GROUP`, `LP_NONE` | Đúng ma trận mục 7.1 cho cả tổng, chi tiết và xuất; không lộ tổng ngoài quyền |
| Bàn giao phát triển | Chủ chỉ tiêu xác nhận công thức; chủ nguồn xác nhận mapping; quản trị bảo mật xác nhận ma trận | Đủ hiện thực sandbox theo fixture; production vẫn bị chặn đến khi đủ bằng chứng mục 8.3 |

**Vì sao chọn thiết kế này?** Giữ khóa sáu trường để R01/R06 không đè nhau; giữ dòng chứng từ để phát hiện mất cặp đảo R04/R05 dù tổng không đổi; tách mã tiền để không tạo tổng hỗn hợp; chọn thay thế full snapshot để chưa phải dựa vào một cơ chế delta chưa được chứng minh. Mục 6 phân tích thêm phản ví dụ và giới hạn của từng lựa chọn.

**Nhánh ngoại lệ cụ thể:** nếu lần tải kế tiếp gặp R02 thiếu mã tiền như E5, không được loại riêng R02 rồi công bố 90 triệu VND như thể là doanh thu mới. Cổng kiểm tra bắt buộc FAIL, giữ `LP_INIT_001` với 150 triệu VND và 1.800 USD, đồng thời hiển thị mốc cũ và lỗi cập nhật. Chỉ chạy lại sau khi dữ liệu được sửa; không thêm quyền hay tự gán VND để làm qua cổng kiểm tra.

## 6. Quyết định thiết kế kèm lý do và phản ví dụ

### 6.1. Giữ chi tiết, không lấy tổng làm nguồn duy nhất

Chọn nguồn có hạt dòng vì yêu cầu phải truy về chứng từ. Nếu chỉ giữ tổng theo tháng/công ty, có thể số cuối đúng nhưng không phát hiện mất R04 và R05 vì chúng triệt tiêu nhau. Bằng chứng nghiệm thu vì vậy bao gồm cả tổng, số dòng và tập khóa.

Không dùng phép `DISTINCT` phủ toàn bộ kết quả để chữa join sai. Nó có thể che lỗi trong một mẫu và xóa hai dòng hợp lệ trùng các cột được chọn ở mẫu khác. Phải sửa quan hệ hoặc khôi phục đủ thành phần khóa.

### 6.2. Tách text ra khỏi nguồn số liệu phiên bản đầu

Nguồn dòng chỉ giữ mã công ty/tài khoản. Text phục vụ hiển thị do một lớp riêng cung cấp, với ngôn ngữ được xác định. Quyết định này giúp đội phát triển chứng minh số liệu không thay đổi khi bổ sung nhãn.

Ca lỗi giả lập: text công ty 1000 có hai dòng `VI` và `EN`. Nối chỉ bằng `CompanyCode` làm năm dòng R01–R05 thành mười dòng, và doanh thu 150 triệu thành 300 triệu VND. Chỉ sửa cardinality khai báo mà không bổ sung điều kiện ngôn ngữ không giải quyết được gốc lỗi.

Nếu lớp hiển thị dùng ngôn ngữ `VI`, text thiếu thì vẫn giữ dòng tiền và hiển thị mã công ty; không đổi thành inner join rồi mất dữ liệu. Hợp đồng text cần đảm bảo tối đa một bản ghi phù hợp cho mỗi khóa và ngôn ngữ ở mốc hiệu lực cần dùng. Nếu có nhiều bản ghi hợp lệ, báo lỗi chất lượng thay vì tự lấy một bản bất kỳ.

### 6.3. Giữ nguyên mã tiền, không quy đổi ngầm

Do hai công ty dùng hai mã tiền, phiên bản này trình bày hai nhóm độc lập. Điều đó tránh đưa một lựa chọn tỷ giá chưa được chấp thuận vào mã nguồn. Khi có yêu cầu “doanh thu tập đoàn bằng VND”, phải tạo quyết định mới về loại tỷ giá, ngày quy đổi, thiếu tỷ giá và làm tròn.

### 6.4. Full snapshot thay vì delta chưa được chứng minh

Fixture nhỏ, chạy một lần mỗi ngày nên chọn full snapshot. Ngày công bố và lần tải được lưu để người dùng biết mốc số liệu. `LastChangedAt` không được dùng làm watermark cho đến khi có thiết kế và bằng chứng delta riêng.

Trong tình huống giả lập, phạm vi mỗi lần tải là **toàn bộ dữ liệu của hai công ty, ledger 0L và tháng 11/2026 theo hợp đồng**. Đích thay thế nguyên phạm vi này sau thành công; không append. Khi bổ sung kỳ khác trong tương lai, phải định nghĩa phân vùng và phạm vi thay thế, không để một lần tải tháng 12 vô tình xóa tháng 11.

### 6.5. Bảo mật là hai hợp đồng nối tiếp

Danh tính kỹ thuật có thể cần đọc cả hai công ty để xây snapshot, còn người dùng công ty 1000 chỉ được xem công ty 1000. Quyền nguồn và quyền đích phải được xác nhận riêng. Sau khi dữ liệu được sao chép, không được cho rằng DCL tại nguồn tự theo dữ liệu sang đích.

Trong ABAP CDS, access control có quy tắc áp dụng theo entity và cách truy cập. Chỉ thấy annotation liên quan quyền chưa chứng minh mọi đường tiêu thụ đã lọc đúng. Đặc biệt phải kiểm tra entity được đọc thực tế thay vì suy quyền tự lan qua mọi lớp view. [SAP Help: Access Control](https://help.sap.com/docs/abap-cloud/abap-data-models/cds-authorization-concept).

## 7. Quyền, cập nhật và vận hành trong hồ sơ mẫu

### 7.1. Ma trận danh tính và dữ liệu được thấy

Ma trận dưới là chính sách của bài học. Nhóm bảo mật phải chuyển nó thành cấu hình phù hợp với runtime đã chọn, không chỉ thêm một bộ lọc giao diện.

| Danh tính giả lập | Vai trò | Dữ liệu nguồn/đích cho phép | Kết quả báo cáo ban đầu |
|---|---|---|---|
| `LP_LOAD` | Tài khoản tiến trình tải | Nguồn trong phạm vi hợp đồng của 1000 và 2000 | Không phải người dùng tương tác của dashboard |
| `LP_U1000` | Người dùng công ty 1000 | Đích chỉ công ty 1000 | 5 dòng; 150000000.00 VND |
| `LP_U2000` | Người dùng công ty 2000 | Đích chỉ công ty 2000 | 2 dòng; 1800.00 USD |
| `LP_GROUP` | Người dùng được xem cả hai công ty | Đích cả hai công ty, vẫn tách mã tiền | 7 dòng; hai nhóm tiền riêng |
| `LP_NONE` | Không có quyền dữ liệu nghiệp vụ | Không được lấy dòng chi tiết hoặc tổng nghiệp vụ | Bị từ chối hoặc không có dữ liệu theo thiết kế runtime; không rò tổng |

Các ca kiểm thử phải bao gồm đường lấy chi tiết, xuất dữ liệu và truy cập trực tiếp giao diện được công bố, không chỉ tile. Phản hồi “không có quyền” phải được phân biệt với “được phép nhưng kỳ này không phát sinh”. Không đánh dấu dữ liệu bằng 0 khi thực tế truy cập bị chặn.

Nếu báo cáo hiển thị tổng công ty 1000 là 150 triệu nhưng danh sách chi tiết có thêm R06, cấu hình vẫn thất bại bảo mật dù tổng đang tình cờ không đổi ở góc nhìn nào đó. Không khắc phục bằng cách cấp thêm quyền công ty 2000 cho người dùng 1000.

### 7.2. Hợp đồng tải snapshot

Đây là mục tiêu thiết kế của bài tập, không phải số đo benchmark SAP:

1. Chạy theo lịch 07:00 `Asia/Ho_Chi_Minh`; kỳ nghiệp vụ vẫn dựa trên `PostingDate`, không dựa trên múi giờ tiến trình.
2. Tạo mã lần tải duy nhất, đọc toàn bộ phạm vi và ghi vào vùng chuẩn bị, chưa thay snapshot được công bố.
3. Kiểm tra trường bắt buộc, khóa, tổng theo công ty/mã tiền, số dòng và số bản ghi bị loại theo lý do.
4. Chỉ công bố snapshot mới sau khi tất cả kiểm tra bắt buộc PASS. Việc chuyển sang snapshot mới phải tránh cho người đọc thấy nửa bộ cũ, nửa bộ mới.
5. Khi lỗi đọc, lỗi kiểm tra hoặc lỗi ghi, giữ snapshot đã công bố trước đó, báo trạng thái cập nhật thất bại và mốc snapshot cũ.
6. Chạy lại cùng đầu vào tạo cùng tập dòng nghiệp vụ và tổng tiền, dù `LoadRunId` thay đổi. Không cộng dồn số tiền do chạy lại.

Mục tiêu sandbox là công bố trong 15 phút với bộ dữ liệu kiểm thử mở rộng đã thống nhất; fixture 11 dòng chỉ kiểm tra đúng sai, **không đủ chứng minh hiệu năng**. Muốn nghiệm thu SLA thực tế phải ghi quy mô dữ liệu, độ rộng dòng, concurrency, đường kết nối và phép đo cụ thể. Không nêu một thời gian chạy kỳ vọng như cam kết nền tảng.

### 7.3. Ngoại lệ dữ liệu đến muộn và xóa trong snapshot

Các ca sau **độc lập**, mỗi ca bắt đầu từ R01–R11 ban đầu. Không cộng dồn thay đổi giữa các ca.
Với ca thêm hoặc sửa dòng, dùng `LastChangedAt = 2026-12-02T00:00:00Z` cho dòng thay đổi; các trường không được nêu giữ theo hợp đồng hoặc quy ước fixture ban đầu. Mỗi ca dùng một `LoadRunId` mới và đầu vào được cố định riêng trong suốt lần đọc. Ca xóa không được giả lập thành một bản ghi tiền bằng 0.


| Ca | Thay đổi ở nguồn fixture | Kết quả mong đợi lần tải mới |
|---|---|---|
| E1 | Thêm R12: LP1/0L/1000/2026/900010/000001, PostingDate 2026-11-30, tài khoản 511000, POSTED, tiền -5000000.00 VND; đến nguồn sau lần tải cũ | Công ty 1000 có 6 dòng và 155000000.00 VND; 2000 không đổi |
| E2 | Sửa riêng tiền R02 từ -60000000.00 thành -65000000.00 | Giữ 7 khóa toàn bộ; 1000 thành 155000000.00 VND |
| E3 | Xóa vật lý R03 khỏi fixture | Snapshot mới không còn R03; 1000 còn 4 dòng và 160000000.00 VND |
| E4 | Thêm một bản sao hoàn toàn của R01 vào đầu vào | Lỗi trùng khóa; không công bố snapshot mới, không cộng thành 250 triệu |
| E5 | R02 có mã tiền rỗng | Lỗi dữ liệu bắt buộc; giữ snapshot cũ và cảnh báo, không loại âm thầm |
| E6 | Nguồn không đọc được trong lúc tải | Không công bố kết quả rỗng để thay dữ liệu cũ; báo tải thất bại |

E3 kiểm tra khả năng đồng bộ trạng thái hiện tại của full snapshot, không hàm ý khuyến nghị xóa chứng từ kế toán thực tế. Với hệ thống thật, xử lý đảo, điều chỉnh, lưu trữ và khả năng xóa phải theo semantics nguồn được tài liệu hóa.

### 7.4. Tín hiệu vận hành cần lưu

Lưu phạm vi lần tải, thời điểm bắt đầu/kết thúc UTC, trạng thái, số dòng đọc, số dòng nhận, số dòng bị loại theo từng quy tắc, số khóa trùng và tổng theo mã tiền. Giữ đường truy vết từ `LoadRunId` tới snapshot được công bố.

Dữ liệu lỗi có thể nhạy cảm. Nhật ký dùng cho người vận hành không mặc nhiên được công bố cho mọi người xem báo cáo. Với ca quyền, bằng chứng nên lưu dưới quyền truy cập phù hợp và chỉ chia sẻ phần cần thiết cho người phê duyệt.

## 8. Luồng bàn giao và các cổng nghiệm thu

```mermaid
flowchart TD
    A[Chốt câu hỏi và chỉ tiêu] --> B[Xác minh nguồn và đường dùng]
    B --> C[Chốt hạt khóa mapping]
    C --> D[Chốt quyền và mốc dữ liệu]
    D --> E[Tạo fixture và kết quả kỳ vọng]
    E --> F[Phát triển sandbox]
    F --> G[Đối chiếu dòng khóa tiền]
    G --> H{Đủ bằng chứng cho môi trường đích?}
    H -->|Có| I[Phê duyệt phát hành đúng phạm vi]
    H -->|Không| J[Ghi blocker và chủ xử lý]
    J --> B
```

### 8.1. Tiêu chí nghiệm thu cụ thể cho hồ sơ mẫu

| Mã | Thao tác | Điều kiện PASS |
|---|---|---|
| T01 | Đọc fixture gốc theo contract | Chỉ nhận R01–R07; 7 dòng, 7 khóa |
| T02 | Tổng công ty 1000 | 150000000.00 VND và đủ tập R01–R05 |
| T03 | Tổng công ty 2000 | 1800.00 USD và đủ R06–R07 |
| T04 | Kiểm tra phạm vi | R08 ngày ngoài kỳ, R09 chưa posted, R10 sai tài khoản, R11 sai ledger đều bị loại đúng lý do |
| T05 | Tìm số chứng từ 900001 | R01 và R06 cùng tồn tại theo khóa đầy đủ; R11 không vào phạm vi |
| T06 | Bổ sung text hai ngôn ngữ | Số dòng và tiền không đổi; nhãn theo ngôn ngữ đã chọn |
| T07 | Thiếu text VI cho 1000 | Vẫn 5 dòng của 1000; hiện mã thay vì mất tiền |
| T08 | `LP_U1000` lấy tổng và chi tiết | Chỉ nhận R01–R05; không truy cập được R06/R07 qua đường khác |
| T09 | `LP_NONE` truy cập | Không lộ dòng hoặc tổng nghiệp vụ |
| T10 | Tải lại cùng fixture | Nghiệp vụ vẫn 7 dòng và hai tổng như cũ, không nhân đôi |
| T11 | E1 và E2, chạy từng ca độc lập | Đúng số dòng, khóa và 155 triệu của từng ca |
| T12 | E3 xóa trong fixture | Không còn R03 ở snapshot mới, 1000 thành 160 triệu |
| T13 | E4 hoặc E5, chạy độc lập | Tải FAIL, snapshot cũ được giữ và lỗi có thể truy vết |
| T14 | Lỗi nguồn E6 | Không thay snapshot bằng bộ rỗng, có tín hiệu cập nhật lỗi |
| T15 | Lần tải thành công | Metadata đích xác định được cùng một snapshot đã công bố |

Với số tiền fixture, yêu cầu đúng chính xác đến hai chữ số thập phân; không có phép quy đổi nên dung sai cộng là `0.00` trong cùng mã tiền. Không dùng một dung sai phần trăm chung để che mất dòng. Với dữ liệu thật có quy đổi hoặc làm tròn, phải định nghĩa dung sai riêng kèm lý do, đồng thời vẫn kiểm tra tập khóa và tổng tiền gốc.

### 8.2. Hồ sơ bằng chứng của một ca đối chiếu

Ví dụ T02 phải lưu đủ:

- Phiên bản contract `LP-REV-SRC/1.0` và `LoadRunId` được kiểm thử.
- Tài khoản/danh tính kiểm thử, phạm vi quyền và bộ lọc có hiệu lực.
- Tập khóa R01–R05 với tiền gốc, tiền sau chuyển dấu và mã tiền.
- Phép cộng 150000000.00 VND, số dòng 5 và số khóa phân biệt 5.
- Kết quả giao diện đích và cách tái hiện chi tiết từ tổng.
- Kết luận PASS/FAIL cùng người kiểm tra; nếu FAIL, chỉ rõ dòng hoặc quy tắc khác biệt.

Một ảnh màn hình tổng 150 triệu không đủ vì không chứng minh đúng tập dòng. Một truy vấn chạy bằng tài khoản quản trị cũng không chứng minh quyền người dùng kinh doanh đã đúng.

### 8.3. Điều kiện dừng trước production

Dù sandbox PASS, dừng phát hành nếu còn một trong các vấn đề sau:

- Chưa xác minh nguồn thật và quyền sử dụng qua đường kết nối production.
- Mapping còn dùng tên fixture thay cho field kỹ thuật đã được kiểm chứng.
- Chưa quyết định ledger, phạm vi tài khoản, dấu hoặc ngữ nghĩa cập nhật của nguồn thật.
- Chưa có bằng chứng quyền ở giao diện tiêu thụ thực tế.
- Chưa kiểm tra quy mô và mục tiêu cập nhật đã cam kết với người dùng.
- Nguồn/element đã deprecated nhưng chưa có đánh giá ảnh hưởng và kế hoạch phù hợp.

Vòng đời nguồn phải được quản lý ở cả mức view và element. Khi có successor hoặc kế hoạch decommissioning, hồ sơ ghi tác động tới mapping, kiểm thử và lịch chuyển đổi; không đổi nguồn chỉ dựa trên tên giống nhau. [SAP Help: Lifecycle of a Released CDS View](https://help.sap.com/docs/SAP_S4HANA_CLOUD/0f69f8fb28ac4bf48d2b57b9637e81fa/a83833b222a34414998d74fff2e86a34.html?locale=en-US).

## Lỗi thường gặp và cách sửa

| Sai sót | Hệ quả quan sát được | Cách sửa trong hồ sơ |
|---|---|---|
| Chỉ ghi tên CDS và vài cột | Người phát triển tự chọn hạt, bộ lọc và dấu | Chốt contract cùng fixture và kết quả kỳ vọng |
| Ghi “Released” mà không ghi mục đích/release | Dùng một đối tượng sai đường hỗ trợ | Lưu bằng chứng contract/capability và đường tiêu thụ |
| Dùng số chứng từ làm khóa duy nhất | Công ty này đè dữ liệu công ty khác | Ghi đủ khóa và ca cùng số khác công ty/năm |
| Cộng tiền công ty của mọi công ty | Tổng trộn USD và VND | Giữ mã tiền trong hạt tổng; thêm hợp đồng quy đổi nếu cần |
| Đảo dấu theo cả amount và nợ/có | Doanh thu hoặc khoản giảm bị sai dấu | Quy định rõ nguồn đã signed hay chưa, đưa ví dụ từng loại dòng |
| Xóa cặp đảo chỉ vì tổng bằng 0 | Mất dấu vết chứng từ dù tổng không đổi | Giữ cả dòng hợp lệ; kiểm tra khóa và số dòng |
| Nối text không có ngôn ngữ | Nhân dòng và nhân số tiền | Ghi đủ điều kiện join, kiểm chứng trước/sau nối |
| Dùng `DISTINCT` chữa join | Che lỗi và có thể làm mất dòng hợp lệ | Sửa quan hệ, hạt và khóa thay vì khử trùng mù |
| Gọi timestamp là “delta” | Không bắt được xóa hoặc dữ liệu đến muộn | Ghi cơ chế được chứng minh; nếu chưa có, không tuyên bố delta |
| Chỉ thử bằng tài khoản mạnh nhất | Người dùng thật có thể thiếu dữ liệu hoặc thấy quá quyền | Ma trận danh tính, thử tổng, chi tiết và xuất dữ liệu |
| Tải lỗi nhưng công bố số 0 | Người dùng hiểu sai tình hình kinh doanh | Giữ snapshot cũ, hiện mốc dữ liệu và cảnh báo lỗi |
| Copy contract sandbox sang production | Tạo cảm giác đã kiểm chứng hệ thống thật | Phê duyệt theo môi trường và bằng chứng riêng |

## Bài thực hành

Các bài dưới đây độc lập, dùng fixture ban đầu R01–R11 trừ khi đề nói rõ thay đổi. Không áp dụng thay đổi của bài trước sang bài sau.

### Bài 1 — Sửa khóa đích

Đề xuất ban đầu dùng `AccountingDocument + LedgerGLLineItem` làm khóa và giữ bản ghi cuối cùng gặp được. Giả sử thứ tự đầu vào R01 đến R11 và đã lọc đúng ledger trước khi ghi đích.

1. Chỉ ra hai dòng hợp lệ sẽ xung đột khóa.
2. Viết khóa đầy đủ theo contract.
3. Giải thích vì sao kiểm tra tổng chung không phải cách chấp nhận được để bỏ qua lỗi này.
4. Viết một ca nghiệm thu có dữ kiện, thao tác và kết quả mong đợi.

### Bài 2 — Nối text

Text công ty 1000 có hai dòng: `(1000, VI, Công ty Việt)` và `(1000, EN, Vietnam Company)`. Text công ty 2000 cũng có hai dòng VI/EN. Nhà phát triển nối bằng `CompanyCode`, không lọc ngôn ngữ.

1. Sau nối, có bao nhiêu dòng hợp lệ và hai tổng tiền là bao nhiêu?
2. Bổ sung điều kiện nào và kiểm tra gì để không nhân dòng?
3. Khi text VI của công ty 1000 thiếu, hợp đồng nên làm gì để không mất phát sinh?

### Bài 3 — Hồ sơ tải thay đổi chưa đủ

Nhóm đề nghị dùng `LastChangedAt > lần chạy gần nhất`, append dữ liệu vào đích và gọi là delta. Dữ liệu nguồn xảy ra sửa R02 và xóa R03 như các ca riêng ở mục 7.3.

1. Nêu ba điểm chưa được chứng minh của đề xuất này.
2. Theo contract full snapshot hiện tại, kết quả riêng E2 và E3 là gì?
3. Nếu tải thất bại sau khi đọc được ba dòng, trạng thái công bố phải ra sao?
4. Nêu tối thiểu bốn điều phải bổ sung trước khi đổi sang delta production.

### Bài 4 — Viết trang bàn giao có quyết định dừng

Một ứng viên nguồn thật preview được, có trường tiền và tài khoản phù hợp nhưng chưa có bằng chứng release cho đường dùng dự kiến, chưa xác định loại tiền và chưa thử quyền tài khoản tải.

Viết kết luận tối đa 12 dòng gồm: trạng thái sẵn sàng, ba bằng chứng còn thiếu, chủ xử lý theo vai trò, việc có thể tiến hành trong sandbox và điều không được làm ở production. Không ghi một trạng thái “Approved” chung chung.

## Gợi ý tự đối chiếu bài thực hành

<details>
<summary>Mở sau khi đã tự làm bốn bài</summary>

**Bài 1.** R01 và R06 có cùng số chứng từ và số dòng nhưng thuộc hai công ty; nếu bỏ công ty khỏi khóa sẽ đè nhau. Khóa đúng gồm `SourceSystem`, `Ledger`, `CompanyCode`, `FiscalYear`, `AccountingDocument`, `LedgerGLLineItem`. Không có “tổng tiền chung” hợp lệ giữa VND và USD, và ngay cả tổng cùng mã tiền cũng không chứng minh đúng tập dòng. Ca kiểm thử: Given R01/R06 cùng thuộc phạm vi nguồn, When nạp theo khóa đích, Then cả hai dòng tồn tại, công ty 1000 vẫn 150000000.00 VND và 2000 vẫn 1800.00 USD, không cập nhật chéo.

**Bài 2.** Bảy dòng thành 14; công ty 1000 thành 300000000.00 VND và 2000 thành 3600.00 USD. Cần ràng buộc ngôn ngữ và tính duy nhất của bản ghi text phù hợp, đồng thời kiểm tra số dòng/khóa/tổng trước và sau nối. Dùng quan hệ giữ dòng fact khi thiếu text, hiển thị mã công ty theo contract. Nếu có thời gian hiệu lực trong nguồn thật, phải bổ sung điều kiện hiệu lực đúng, không chỉ ngôn ngữ.

**Bài 3.** Timestamp chưa chứng minh bắt xóa, điểm cắt nhất quán, độ chính xác/thứ tự thời gian hoặc cách cập nhật bản ghi cũ; append làm bản sửa có thể bị cộng thêm. E2 riêng: 7 dòng toàn bộ, 1000 có 155000000.00 VND. E3 riêng: 6 dòng toàn bộ, 1000 có 160000000.00 VND; 2000 giữ 1800.00 USD. Tải dở không được công bố, snapshot cũ và mốc cũ được giữ. Trước delta cần xác minh cơ chế nguồn được hỗ trợ, khởi tạo với điểm bắt đầu nhất quán, ngữ nghĩa insert/update/delete, khóa cập nhật, replay/chạy lại, retention và khôi phục, đối chiếu với full và quyền theo đúng đường kết nối. Không sửa timestamp filter rồi coi như đã xử lý đủ.

**Bài 4.** Kết luận hợp lệ là chưa đủ triển khai tích hợp production. Chủ nguồn xác minh release/capability và đường dùng; chủ chỉ tiêu chốt loại tiền/ngữ nghĩa amount; quản trị bảo mật kiểm chứng tài khoản tải. Có thể xây logic bằng fixture được phê duyệt và ghi rõ phạm vi sandbox. Không được công bố nguồn thật, cấp quyền rộng để “chạy thử cho nhanh” hoặc dùng kết quả preview làm bằng chứng production đã sẵn sàng.

</details>

## Câu hỏi tự kiểm tra

1. Một view được phát hành theo C1 có tự chứng minh nó dùng được như remote API qua mọi bộ kết nối không? Vì sao?
2. Vì sao hợp đồng cần kiểm tra cả tập khóa và số dòng khi tổng doanh thu công ty 1000 đã khớp 150 triệu VND?
3. `SnapshotPublishedAt` khác `PostingDate` và thời điểm đóng băng đầu vào như thế nào?
4. Vì sao DCL trên entity nguồn không đủ để kết luận bảng đích đã bảo vệ người dùng `LP_U1000`?
5. Có được chấp nhận một snapshot không có dòng nào sau lỗi kết nối nếu tổng được biểu diễn bằng 0 không?
6. Một element nguồn bị deprecated nhưng view vẫn chạy: hồ sơ cần cập nhật gì trước khi thay sang successor?

<details>
<summary>Đáp án gợi ý cho sáu câu tự kiểm tra</summary>

1. Không. C1 là hợp đồng sử dụng nội bộ hệ thống; đường remote còn cần giao diện và điều kiện được hỗ trợ tương ứng. Phải kiểm chứng đúng nguồn, release, đường kết nối và danh tính thay vì suy từ chữ Released.
2. Cặp R04/R05 có tác động ròng bằng 0 nên mất cả hai vẫn có thể giữ nguyên tổng. Đủ tập khóa và số dòng mới chứng minh các chứng từ hợp lệ không bị mất hoặc thay thế bởi dòng khác.
3. `PostingDate` quyết định dòng thuộc kỳ nghiệp vụ nào; `SnapshotPublishedAt` là mốc công bố kết quả của một lần tải. Thời điểm cố định đầu vào mô tả trạng thái được đọc, nên mốc công bố muộn hơn không tự chứng minh nguồn đã đóng băng hoặc mọi giao dịch đến trước mốc đó đều được đọc.
4. Bản sao đích có cơ chế quyền và danh tính tiêu thụ riêng. Ngoài ra, quyền CDS không tự động kế thừa qua mọi entity bao; cần kiểm thử entity thực tế và các đường tổng, chi tiết, xuất để bảo đảm không lộ dữ liệu 2000.
5. Không. Lỗi không xác nhận tập nghiệp vụ rỗng; thay snapshot cũ bằng kết quả đó sẽ biến mất dữ liệu thành một kết luận kinh doanh sai. Giữ snapshot cũ, báo thất bại và mốc cũ, chỉ công bố lại sau một lần tải được xác minh thành công.
6. Ghi element bị ảnh hưởng, trạng thái/ngày thay đổi và successor được đề xuất; đối chiếu kiểu, ngữ nghĩa, mapping, quyền và đường dùng. Chạy lại ca nghiệm thu cùng kế hoạch chuyển/khôi phục vì tên tương tự không đảm bảo cùng hợp đồng; ghi rõ phạm vi phê duyệt mới.

</details>

## Checklist nghiệm thu hồ sơ nguồn

- [ ] Phạm vi triển khai ghi rõ môi trường, edition/release và phiên bản hồ sơ.
- [ ] Có định nghĩa chỉ tiêu, tài khoản/chứng từ và các phần ngoài phạm vi.
- [ ] Tên entity, trạng thái, capability và đường tiêu thụ có bằng chứng tương ứng.
- [ ] Hạt và toàn bộ thành phần khóa đã chốt; có ca trùng số khác công ty/năm.
- [ ] Mapping giữ kiểu dữ liệu, số không đầu, NULL và ngữ nghĩa amount/currency.
- [ ] Dấu, phép tổng hợp, quy tắc đảo/điều chỉnh và trục ngày được viết rõ.
- [ ] Join/association có điều kiện, cardinality và kiểm tra không nhân/mất dòng.
- [ ] Quyền nguồn và quyền đích được phân biệt, có ma trận danh tính kiểm thử.
- [ ] Full/delta/federation được chọn rõ; không suy delta từ một trường thời gian.
- [ ] Có quy tắc chạy lại, lỗi, thay thế phạm vi và công bố snapshot.
- [ ] Bộ dữ liệu mẫu tự đủ dữ kiện, kết quả đúng theo dòng/khóa/tiền.
- [ ] Ca ngoại lệ và ca quyền có kết quả mong đợi, không chỉ ghi “kiểm tra”.
- [ ] Dung sai và tiêu chí chặn phát hành được chủ phù hợp chấp thuận.
- [ ] Nguồn bằng chứng, lifecycle, chủ xử lý và phạm vi phê duyệt có thể truy vết.

## Tài liệu tham khảo

Dùng đúng tài liệu cho edition, release và đường tiêu thụ thực tế. Các contract, số liệu và tên `LP` trong bài là thiết kế học tập; nguồn dưới đây xác minh kiến thức sản phẩm, không xác nhận fixture đã tồn tại trong một hệ thống SAP.

1. [SAP Help — Supported Capabilities for CDS Views](https://help.sap.com/docs/SAP_S4HANA_ON-PREMISE/ee6ff9b281d8448f96b4fe6c89f2bdc8/6a6ff32b25dd473080e6aeddbefecfca.html?locale=en-US&state=PRODUCTION&version=2025.002): phân biệt mục đích sử dụng của CDS.
2. [SAP Help — Released APIs](https://help.sap.com/docs/abap-cloud/abap-development-tools-user-guide/released-apis?locale=en-us): phạm vi của trạng thái và hợp đồng phát hành.
3. [SAP Help — SAP S/4HANA On-Premise Connections](https://help.sap.com/docs/SAP_DATASPHERE/be5967d099974c69b77f4549425ca4c0/a49a1e3cc50f4af89711d8306bdd8f26.html?q=data+preview): các đường kết nối và điều kiện nguồn trong SAP Datasphere.
4. [SAP Help — G/L Account Line Item - Raw Data](https://help.sap.com/docs/SAP_S4HANA_CLOUD/c0c54048d35849128be8e872df5bea6d/7fe239a3f2214e2cb36e90d453eee6d3.html): ví dụ cần đọc kỹ ledger, carryforward và khả năng trích xuất.
5. [SAP Help — CDS View Entity, cardinality](https://help.sap.com/docs/abap-cloud/abap-keywords-standard-abap/ABENCDS_CARDINALITY_V2.html): ngữ nghĩa cardinality trong CDS association.
6. [SAP Help — ABAP CDS - Amount Fields](https://help.sap.com/docs/abap-cloud/abap-keyword/ABENCDS_AMOUNT_FIELD.html): mối liên hệ amount và currency.
7. [SAP Help — Access Control](https://help.sap.com/docs/abap-cloud/abap-data-models/cds-authorization-concept): kiểm soát truy cập theo CDS entity và cách dùng.
8. [SAP Help — Lifecycle of a Released CDS View](https://help.sap.com/docs/SAP_S4HANA_CLOUD/0f69f8fb28ac4bf48d2b57b9637e81fa/a83833b222a34414998d74fff2e86a34.html?locale=en-US): vòng đời view/element và thay đổi nguồn.
