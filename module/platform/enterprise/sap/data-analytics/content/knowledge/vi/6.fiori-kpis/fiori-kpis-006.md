# Thiết lập đích điều hướng và tham số truy về chứng từ

> **Trọng tâm bài học:** thiết lập hợp đồng điều hướng trong SAP Fiori để đi từ con số KPI đến đúng tập dòng đóng góp, rồi mở đúng chứng từ nguồn. **Nguyên tắc cốt lõi:** mỗi chặng phải bảo toàn ý nghĩa dữ liệu và khóa nghiệp vụ trong phạm vi quyền của người dùng; mở được một ứng dụng hoặc thấy cùng tổng chưa đủ chứng minh điều hướng đúng.

## Mục tiêu học tập

Sau bài này, bạn có thể:

1. Phân biệt điều hướng từ ô KPI đến báo cáo chi tiết với điều hướng từ một dòng đến chứng từ SAP.
2. Xác định semantic object, action, target mapping và các điều kiện để một người dùng mở được đích.
3. Lập bảng ánh xạ tham số, giữ đủ khóa chứng từ, bộ lọc, đơn vị tiền và ngữ nghĩa thời gian.
4. Thiết kế kiểm thử phát hiện mất bộ lọc, mất số 0 đầu, chọn nhầm hệ thống hoặc sai tập chứng từ dù tổng vẫn bằng nhau.
5. Phân biệt lỗi điều hướng với khác biệt quyền, độ trễ dữ liệu và thay đổi chứng từ sau thời điểm chụp số liệu.
6. Viết tiêu chí nghiệm thu cho chuỗi KPI → dòng đóng góp → chứng từ mà không dùng liên kết như cách vượt phân quyền.

## 1. Bắt đầu từ câu hỏi nghiệp vụ, không bắt đầu từ URL

Giả sử ô KPI hiển thị “Phát sinh phải thu thuần tháng 11: 180.000.000 VND”. Người dùng nhấp vào ô để biết những chứng từ nào tạo ra số đó. Có ít nhất hai nhu cầu khác nhau:

| Điểm xuất phát | Câu hỏi cần trả lời | Đích phù hợp | Ngữ cảnh tối thiểu |
|---|---|---|---|
| Ô KPI tổng hợp | Những dòng nào tạo ra 180 triệu? | Báo cáo danh sách dòng đóng góp | Bộ lọc, tham số tính toán, thước đo, thời điểm dữ liệu, quyền |
| Một cột biểu đồ của khách hàng A | Khách hàng A đóng góp bao nhiêu và từ đâu? | Danh sách chi tiết đã thu hẹp đến A | Bộ lọc toàn cục kết hợp phần tử biểu đồ được chọn |
| Một dòng chứng từ trong danh sách | Nội dung chứng từ này là gì? | Ứng dụng hiển thị đúng loại chứng từ | Khóa nghiệp vụ đầy đủ và hệ thống đích |
| Một dòng kế toán liên quan hóa đơn | Hóa đơn gốc nào phát sinh dòng này? | Ứng dụng hóa đơn sau khi tra quan hệ nguồn | Loại chứng từ tham chiếu và khóa hóa đơn thực tế |

Không gắn nút “Xem chứng từ” vào ô tổng hợp rồi lấy số chứng từ đầu tiên của tập kết quả. Một nhóm có nhiều chứng từ không có một khóa chứng từ duy nhất. Tương tự, nhiều dòng được chọn không đồng nghĩa ứng dụng hiển thị một chứng từ có khả năng nhận nhiều khóa.

Một chuỗi điều hướng đúng phải giữ hai loại bằng chứng:

- **Bằng chứng về tập dữ liệu:** các dòng chi tiết thật sự thuộc cùng định nghĩa KPI.
- **Bằng chứng về danh tính:** dòng được chọn dẫn đến đúng đối tượng nghiệp vụ, không chỉ một đối tượng có cùng số hiển thị.

Trong module SAP Data Analytics, lớp dữ liệu có thể qua CDS, SAP Datasphere, BW/4HANA hoặc sản phẩm dữ liệu trước khi đến giao diện. Việc tổng hợp qua nhiều lớp không được làm mất khóa nguồn cần dùng cho điều hướng. Bài này không hướng dẫn xây lại các mô hình đó; nó xác định thông tin cần được giữ lại để truy về chứng từ an toàn.

## 2. Hiểu intent và target mapping

### 2.1. Bốn khái niệm phải phân biệt

**Semantic object** mô tả đối tượng nghiệp vụ có ý nghĩa đối với điều hướng. **Action** là hành động trên đối tượng đó. Cặp semantic object và action tạo thành **intent**. **Target mapping** liên kết intent với một ứng dụng đích cùng cấu hình liên quan. Đây là cơ chế tách ý định nghiệp vụ khỏi địa chỉ triển khai ứng dụng. [SAP: Configuring Target Mappings with the Launchpad Designer](https://help.sap.com/docs/SAP_S4HANA_ON-PREMISE/ac319d8fa4ea4624b40a58d23e3c4627/33daedef95454af68903ef1238aa0373.html?locale=en-US&state=PRODUCTION&version=2023.000).

Biểu diễn khái niệm:

```text
intent = semanticObject + action
navigationRequest = intent + businessContext
resolvedTarget = ứng dụng phù hợp với cấu hình và người dùng hiện tại
```

Có thể nhận ra intent trong phần hash của một URL launchpad, nhưng không vì thế mà tự ghép toàn bộ URL kỹ thuật. Máy chủ, đường dẫn triển khai và cách chuyển ngữ cảnh có thể khác giữa môi trường. Khi phát triển, dùng cơ chế điều hướng được framework và phiên bản triển khai hỗ trợ; không sao chép một đường dẫn từ môi trường thử nghiệm sang sản xuất.

### 2.2. “Có intent” chưa đồng nghĩa “mở được đích”

SAP nêu rằng đích phải được ánh xạ phù hợp với semantic object, action, tham số, người dùng và loại thiết bị. Vì vậy, một liên kết chạy bằng tài khoản quản trị chưa chứng minh rằng nhân viên kế toán sẽ mở được. [SAP: Developing Navigation to Another SAP Fiori App](https://help.sap.com/docs/SAP_NETWEAVER_750/cc1c7615ee2f4a699a9272453379006c/3a35ab684174415899c98da4931bd6c1.html).

```mermaid
flowchart TD
    A[Ô KPI và ngữ cảnh bộ lọc] --> B[Kiểm tra ngữ cảnh bắt buộc]
    B -->|Đủ| C[Intent đến danh sách đóng góp]
    B -->|Thiếu| X[Thông báo rõ dữ kiện còn thiếu]
    C --> D[Launchpad phân giải đích cho người dùng]
    D --> E[Đích kiểm tra quyền và áp dụng bộ lọc]
    E --> F[Đối chiếu tổng và tập khóa dòng]
    F --> G[Người dùng chọn một dòng]
    G --> H[Intent đến chứng từ với khóa đầy đủ]
    H --> I[Ứng dụng nguồn kiểm tra quyền chứng từ]
    I --> J[Hiển thị đúng chứng từ hoặc từ chối hợp lệ]
```

Một lần mở thành công cần được kiểm tra ở ba tầng:

1. **Phân giải đích:** intent có tìm được ứng dụng phù hợp không?
2. **Nhận ngữ cảnh:** ứng dụng có nhận và sử dụng đúng các tham số không?
3. **Đọc nghiệp vụ:** backend có cho phép đọc đúng chứng từ và trả dữ liệu mong đợi không?

Không gộp ba tầng thành một kết luận “link bị lỗi”.

### 2.3. Không trộn công cụ cấu hình giữa các sản phẩm

Tên màn hình và khả năng cấu hình phụ thuộc SAP S/4HANA Cloud Public Edition, Private Edition, on-premise, phiên bản launchpad, SAPUI5 và loại ứng dụng. Tài liệu Launchpad Designer không phải chỉ dẫn rằng mọi tenant Public Edition đều có cùng quyền cấu hình như on-premise.

Ngay trong tài liệu SAP S/4HANA 2023 được dẫn ở mục 2.1, SAP khuyến cáo không tạo/xóa catalog, tile và target mapping bằng Launchpad Designer nữa; dùng công cụ được hỗ trợ như launchpad app manager cho nội dung tương ứng. Vì vậy, dùng tài liệu đó để hiểu mô hình intent, không mặc định chọn công cụ cũ cho triển khai mới.

Tài liệu tạo Generic Report trong Manage KPIs and Reports mô tả phần Navigation và Target Mapping, bao gồm semantic object, action và tham số ứng dụng. Khi dùng ứng dụng này, đối chiếu đúng tài liệu phiên bản đang triển khai; không suy ra rằng mọi báo cáo, Analytical List Page hay Smart Business đều có cùng trường cấu hình. [SAP: Creating Generic Report Applications](https://help.sap.com/docs/SAP_S4HANA_CLOUD/a630d57fc5004c6383e7a81efee7a8bb/5c9d216318ed4b3d9b083f69119c3225.html).

## 3. Viết hợp đồng điều hướng trước khi cấu hình

**Hợp đồng điều hướng** là thỏa thuận có thể kiểm thử giữa nơi gửi và nơi nhận: mở đâu, cần những trường nào, chúng có nghĩa gì và xử lý ra sao khi thiếu hoặc không hỗ trợ. Đây là tài liệu thiết kế của nhóm, không phải một định dạng cấu hình SAP bắt buộc.

### 3.1. Hai hợp đồng riêng cho hai chặng

Ví dụ sau hoàn toàn là thiết kế đào tạo. Hai semantic object bắt đầu bằng `ZTraining` chưa đại diện cho ứng dụng hay nội dung SAP có sẵn. Không nhập nguyên mẫu này vào một hệ thống thật.

```yaml
# Hợp đồng minh họa, không phải file cấu hình SAP để triển khai.
contractId: AR_FLOW_TO_CONTRIBUTIONS_V1
sourceMeaning: Phát sinh phải thu thuần, không phải số dư còn mở
intent:
  semanticObject: ZTrainingARFlow
  action: analyze
targetKind: contribution-list
requiredBusinessContext:
  CompanyCode: string
  FiscalYear: string
  Ledger: string
  PostingDateRange: inclusive-date-range
  Customer: string
  CurrencyRole: string
  CurrencyCode: string
contextMetadata:
  MeasureId: AR_SIGNED_FLOW
  SourceSnapshotId: TRAINING_T0
failurePolicy: Không tự mở danh sách không giới hạn khi thiếu phạm vi
```

```yaml
# Chặng từ một dòng đến một chứng từ, cũng chỉ là hợp đồng minh họa.
contractId: CONTRIBUTION_TO_ACCOUNTING_DOCUMENT_V1
intent:
  semanticObject: ZTrainingAccountingDocument
  action: display
targetKind: single-document
routingContext:
  SourceSystem: S4_TRAINING
requiredDocumentKey:
  CompanyCode: string
  FiscalYear: string
  AccountingDocument: string
optionalFocus:
  Ledger: Chỉ dùng nếu ứng dụng đích hỗ trợ
  SourceLineItem: Chỉ dùng sau khi xác minh đúng loại số dòng
failurePolicy: Không đoán công ty, năm hoặc chứng từ
```

`SourceSnapshotId`, `CurrencyRole` hay `MeasureId` là metadata do hợp đồng đào tạo đặt tên. Chúng không tự trở thành tham số inbound của ứng dụng SAP. Nếu đích không nhận metadata đó, giữ ở lớp báo cáo hoặc hồ sơ đối chiếu; không đưa thêm vào intent rồi giả định đích đã áp dụng.

### 3.2. Bảng ánh xạ phải ghi cả ý nghĩa lẫn hình thức

| Thuộc tính nguồn | Ý nghĩa | Dạng truyền dự kiến | Kiểm tra ở đích |
|---|---|---|---|
| CompanyCode | Công ty chịu nghiệp vụ | Một mã dạng chuỗi | Đúng công ty, không bị mặc định người dùng thay thế |
| FiscalYear | Năm tài chính của khóa chứng từ | Chuỗi bốn ký tự trong ví dụ | Không lấy năm của ngày hiện tại |
| Ledger | Phạm vi sổ kế toán của thước đo | Một giá trị được đích danh sách hỗ trợ | Không nhân đôi giữa các ledger |
| PostingDate | Ngày hạch toán dùng chọn dòng | Khoảng ngày hoặc selection context phù hợp | Không bị đổi thành ngày chứng từ |
| Customer | Đối tượng phải thu trong KPI | Khóa đúng định dạng inbound | Không truyền tên hiển thị thay mã |
| AccountingDocument | Số chứng từ kế toán | Chuỗi giữ số 0 đầu | Cùng khóa công ty và năm |
| SourceLineItem | Dòng nguồn có đóng góp | Khóa dòng theo mô hình nguồn | Không nhầm số dòng FI với số dòng ở grain khác |
| CurrencyCode và vai trò tiền | Đơn vị và loại số tiền | Chỉ truyền phần đích hỗ trợ | VND trong ví dụ; không trộn tiền giao dịch và tiền công ty |

Mỗi dòng còn cần người sở hữu, tính bắt buộc, quy tắc chuyển đổi, cách xử lý rỗng, khả năng nhiều giá trị và ca kiểm thử. Tên giống nhau chưa đủ: `Customer` ở hai báo cáo có thể là sold-to party, payer hoặc khách hàng trên dòng kế toán.

## 4. Giữ đủ khóa để không mở nhầm chứng từ

### 4.1. Số chứng từ không phải định danh toàn cục

Với chứng từ kế toán trong phạm vi một hệ thống/client xác định, phải xác minh tổ hợp công ty, năm tài chính và số chứng từ. SAP mô tả việc tìm chứng từ theo các thuộc tính này trong value help `I_AccountingDocumentStdVH`; đây là nguồn tham khảo về ngữ nghĩa trường, không phải đề xuất dùng view value help làm nguồn lấy toàn bộ số liệu nghiệp vụ. [SAP: Accounting Document](https://help.sap.com/docs/SAP_S4HANA_CLOUD/c0c54048d35849128be8e872df5bea6d/deb6481153924d84845189c6827f68a4.html).

Ví dụ ba đối tượng khác nhau:

```text
S4_A / client 100 / 1000 / 2026 / 1900000101
S4_A / client 100 / 2000 / 2026 / 1900000101
S4_A / client 100 / 1000 / 2025 / 1900000101
```

Nếu báo cáo hợp nhất hai hệ thống, thêm hệ thống nguồn vào khóa dòng và quy tắc chọn đích. Client hoặc định danh nguồn phải được quản lý theo kiến trúc kết nối, không phải để người dùng tùy ý sửa một chuỗi nhằm truy cập hệ thống khác.

Khóa tại **grain dòng dữ liệu** có thể cần thêm ledger và số dòng tương ứng với mô hình. Không khẳng định một tên trường item ở mô hình CDS này luôn tương đương item của mô hình khác. Nếu muốn đưa tiêu điểm vào một dòng của ứng dụng đích, cần xác minh ánh xạ đó riêng.

### 4.2. Không đánh đồng các họ chứng từ

Số hóa đơn bán hàng, số chứng từ kế toán và số chứng từ thanh toán không thể thay thế nhau chỉ vì đều gồm chữ số. Khi nguồn là hóa đơn, cần xác định muốn mở hóa đơn hay bút toán kế toán phát sinh từ hóa đơn. Muốn chuyển họ chứng từ phải dùng quan hệ tham chiếu được mô hình nghiệp vụ cung cấp và kiểm tra trường hợp một-nhiều.

Ví dụ, một dòng doanh thu tổng hợp theo đơn bán hàng không mặc nhiên có một hóa đơn và một chứng từ kế toán duy nhất. Đích trung gian có thể là danh sách chứng từ liên quan, thay vì một màn hình chứng từ cụ thể.

### 4.3. Giữ khóa như dữ liệu, không như văn bản trình bày

- Giữ số 0 đầu của mã khách hàng, số chứng từ và số dòng theo hợp đồng inbound thực tế.
- Không dùng nhãn “Công ty miền Nam” thay khóa `1000`.
- Không lấy số chứng từ đã rút gọn hoặc có ký tự trang trí từ giao diện.
- Không ép khóa sang kiểu số để “chuẩn hóa”; phép ép đó có thể làm mất thông tin.
- Chỉ chuyển đổi giữa dạng nội bộ và bên ngoài khi biết rõ quy tắc trường và đích nhận dạng nào.
- Không coi giá trị rỗng, chuỗi `""` và mã `0000` là cùng một trường hợp.

Đầu ra của chặng mở chứng từ phải được kiểm chứng bằng khóa đầy đủ hiển thị hoặc trả về từ đích, không chỉ bằng tiêu đề màn hình “Chứng từ 1900000101”.

## 5. Quản lý tham số, bộ lọc và trạng thái ứng dụng

### 5.1. Ba nhóm thông tin không nên nhập làm một

| Nhóm | Ví dụ | Vai trò |
|---|---|---|
| Tham số tính toán/truy vấn | Ngày khóa sổ, loại tỷ giá nếu truy vấn có định nghĩa | Có thể làm thay đổi cách tính kết quả |
| Bộ lọc tập dữ liệu | Công ty, khách hàng, khoảng ngày hạch toán | Chọn các dòng thuộc phạm vi phân tích |
| Khóa/tiêu điểm điều hướng | Công ty + năm + chứng từ | Xác định đối tượng cần mở |

Một tham số CDS không tự trở thành filter field trong ứng dụng khác. Một khoảng ngày có hai đầu không nên bị biến thành một giá trị chuỗi mà đích hiểu như một ngày. Với KPI số dư tại ngày, bỏ ngày khóa sổ có thể làm sai cả ý nghĩa dù công ty và tài khoản vẫn đúng.

### 5.2. Ngữ cảnh phức tạp cần cơ chế tương thích

SAP mô tả selection variant là cách biểu diễn ngữ cảnh lựa chọn phức tạp hơn các tham số đơn, có thể có select options và ranges. Điều đó không có nghĩa mọi ứng dụng đích đều hiểu cùng một selection variant. Phải xác nhận khả năng của cặp nguồn–đích và framework đang dùng. [SAP: Selection Variants](https://help.sap.com/docs/ABAP_PLATFORM_NEW/a7b390faab1140c087b8926571e942b7/6dbcc74e162b40a38bb64a2b56d4d6fd.html?locale=en-US).

Ví dụ nghiệp vụ, không phải payload chuẩn để dán vào URL:

```text
CompanyCode: nhận 1000 hoặc 2000
PostingDate: từ 2026-11-01 đến hết 2026-11-30
Customer: nhận A, loại trừ B
```

Ba câu hỏi bắt buộc:

1. Đích có nhận nhiều công ty hay chỉ một công ty?
2. Đích có giữ phép loại trừ hay chỉ nhận danh sách giá trị bao gồm?
3. Đích có giữ đúng toán tử và hai đầu khoảng ngày không?

Không truyền `1000,2000` dưới dạng một mã công ty rồi giả định đó là hai mã. Không lặng lẽ lấy giá trị đầu tiên. Nếu đích chỉ nhận một chứng từ, yêu cầu chọn một dòng. Nếu đích danh sách không nhận đủ biểu thức, chọn đích tương thích hoặc báo rõ giới hạn trước khi điều hướng, thay vì tải phạm vi rộng hơn mà không thông báo.

### 5.3. Mặc định hữu ích nhưng không được che lỗi thiếu khóa

Target mapping có thể định nghĩa tham số bắt buộc, tùy chọn, giá trị mặc định và ánh xạ tên. Tài liệu app manager cũng mô tả cách xử lý tham số bổ sung. Kiểm tra đúng cấu hình và phiên bản thay vì cho rằng mọi trường chưa khai báo đều sẽ được truyền qua. [SAP: Maintaining Parameters](https://help.sap.com/docs/ABAP_PLATFORM_NEW/a7b390faab1140c087b8926571e942b7/ca1593cc9dc34c3fa302887312a9def1.html?locale=en-US&state=PRODUCTION&version=202510.002).

Cần tách:

- **Mặc định thao tác:** người dùng mở ứng dụng độc lập và muốn có sẵn công ty thường dùng.
- **Khóa chứng từ được chọn:** phải đến từ chính dòng đã chọn; không dùng mặc định để bù năm hoặc công ty bị thiếu.
- **Biến thể lưu:** có thể tác động bộ lọc ở đích; phải được kiểm thử cùng ngữ cảnh điều hướng.

SAP Fiori elements có quy tắc riêng cho default filter values và navigation context. Vì khác biệt phiên bản, kiểu OData và ứng dụng, không đặt một thứ tự ưu tiên chung cho mọi Fiori app. Bằng chứng quyết định là bộ lọc có hiệu lực sau khởi động và truy vấn thực sự gửi đi. [SAP: Configuring Default Filter Values](https://help.sap.com/docs/SAPUI5/b2f662dd9d7a4ec680056733050b4d34/f27ad7bc1f9c4b0d947b1fb18c37e94c.html?version=1.145).

Trong bài thực hành, yêu cầu cụ thể là: nguồn truyền công ty `1000`, dù mặc định người dùng là `2000`, đích phải thể hiện và truy vấn `1000`, hoặc dừng với lỗi rõ ràng. Nếu đích truy vấn `2000`, ca kiểm thử thất bại. Đây là tiêu chí thiết kế của ví dụ, không phải khẳng định mọi ứng dụng tự bảo đảm như vậy.

### 5.4. Thời gian và tiền tệ là một phần của ngữ cảnh

- Phân biệt ngày hạch toán, ngày chứng từ, ngày tạo, ngày đến hạn và ngày chốt số dư.
- Khoảng ngày phải xác định có bao gồm hai đầu không; timestamp phải chỉ rõ múi giờ.
- Năm tài chính không nhất thiết trùng năm lịch; kỳ tài chính không nhất thiết là tháng lịch.
- Cùng mã tiền tệ chưa đủ nếu nguồn dùng tiền công ty còn đích hiển thị tiền giao dịch.
- Nếu có quy đổi tiền, cần lưu ngày quy đổi, loại tỷ giá và quy tắc tổng hợp để đối chiếu; không truyền một mã tiền tệ rồi coi như đã tái tạo phép quy đổi.
- Các chỉ tiêu tỷ lệ hoặc đếm phân biệt không thể đối chiếu bằng cách cộng tùy tiện các giá trị từng dòng. Trước hết phải giữ đúng công thức và grain.

## 6. Quy trình cấu hình có kiểm soát

Thực hiện trong môi trường học tập hoặc kiểm thử được cấp phép. Bài này không giả định đã truy cập tenant, tạo target mapping hay thay đổi quyền thật.

### Bước 1: Ghi nhận nơi gửi và ý nghĩa cú nhấp

Ghi tên báo cáo/KPI, phiên bản đánh giá nếu có, measure, mô hình nguồn, bộ lọc đang áp dụng và grain dữ liệu. Quyết định cú nhấp mở tập dòng đóng góp hay mở một đối tượng đơn. Với cột biểu đồ, ghi rõ dimension value được chọn kết hợp với filter bar như thế nào.

### Bước 2: Chọn đúng ứng dụng đích

Tra tài liệu ứng dụng và SAP Fiori Apps Reference Library theo đúng sản phẩm/phiên bản triển khai. Ghi lại tên ứng dụng, định danh kỹ thuật đã xác minh, intent inbound, tham số, loại thiết bị và cấu hình liên quan. Không đoán app ID hoặc semantic action từ tên tiếng Việt.

Nếu có nhiều đích cùng semantic object, xác định action người dùng cần. Trong SAP Fiori elements, liên kết semantic có thể cho người dùng chọn giữa nhiều đích; hành vi chi tiết tùy cấu hình và phiên bản. [SAP: Navigation from an App (Outbound Navigation)](https://help.sap.com/docs/SAPUI5/b2f662dd9d7a4ec680056733050b4d34/c35fa60228f44317a68afe661e945754.html?version=1.145).

### Bước 3: Chốt hợp đồng inbound/outbound

Lập bảng của mục 3 cho từng chặng. Với một ứng dụng chuẩn, lấy tên tham số từ hợp đồng thật, không đổi tên chỉ cho đẹp. Nếu có mapping tên nguồn sang tên đích, ghi cả hai để tránh hiểu ngược chiều. Chỉ định trường bắt buộc và chính sách khi không thể bảo toàn ngữ cảnh.

### Bước 4: Cấu hình bằng công cụ phù hợp triển khai

Trong phạm vi được cấp quyền, dùng công cụ quản trị nội dung launchpad và cấu hình báo cáo của đúng hệ thống. Kiểm tra target mapping, nội dung được gán cho vai trò, định tuyến hệ thống/dịch vụ và các thành phần ứng dụng cần thiết. Không xóa hay thay nội dung chuẩn chỉ để một ca thử chạy được.

Đối với Fiori elements có thể cấu hình outbound bằng annotations hoặc app descriptor tùy trường hợp. Phân biệt semantic link, nút hành động và việc điều hướng dòng mặc định. Không thêm extension tùy chỉnh trước khi kiểm tra framework đã hỗ trợ nhu cầu hay chưa; API và điểm mở rộng của OData V2/V4 không hoán đổi tùy ý.

### Bước 5: Kiểm tra tham số tại nơi nhận

Dùng tài khoản thử đúng vai trò. Ghi yêu cầu điều hướng, target được chọn, startup context, bộ lọc có hiệu lực và khóa trả về. Không chỉ kiểm tra chuỗi URL, vì ngữ cảnh có thể đi qua trạng thái ứng dụng thay vì hiện toàn bộ trong URL.

### Bước 6: Kiểm tra dữ liệu, quyền và quay lại

Đối chiếu theo fixture ở mục 7. Thử người dùng thiếu quyền và tham số không hợp lệ. Khi quay lại báo cáo, xác minh bộ lọc và vị trí đang xem được phục hồi phù hợp với trải nghiệm đã cam kết. Ghi rõ nếu quay lại làm mới số liệu, thay vì ngầm coi đó là cùng ảnh chụp dữ liệu.

### Bước 7: Lưu bằng chứng trước khi chuyển môi trường

Lưu hợp đồng, cấu hình đích liên quan, kết quả kiểm thử theo vai trò và cách đối chiếu. Khi vận chuyển thay đổi, kiểm tra lại định tuyến, vai trò và tham số ở môi trường nhận; tên intent giống nhau không chứng minh hai môi trường cùng ánh xạ đến đúng hệ thống.

## 7. Ví dụ hoàn chỉnh: từ 180 triệu đến đúng chứng từ

### 7.1. Định nghĩa dữ liệu học tập

Tất cả dữ kiện dưới đây là giả lập, không phải trích xuất SAP thật.

- Hệ thống nguồn `S4_TRAINING`, một client đào tạo đã cố định.
- Công ty `1000`, ledger `0L`, năm tài chính `2026`.
- Trong tình huống này, năm tài chính trùng năm lịch; kỳ 11 là tháng 11.
- Ngày hạch toán từ `2026-11-01` đến `2026-11-30`, bao gồm hai đầu.
- Khách hàng `A`; `A` và `B` là nhãn khóa học tập, không giả định định dạng mã khách hàng thật.
- Measure là **tổng phát sinh có dấu trên các dòng phải thu**, bằng VND, không phải số dư khoản phải thu còn mở.
- Có tính cả dòng gốc và dòng đảo nếu chúng thuộc phạm vi; không tự loại cặp đảo chỉ vì tổng cặp bằng 0.
- Thời điểm chụp `T0 = 2026-12-17T08:00:00+07:00`; không có chuyển đổi tiền tệ.
- Grain nguồn trong ví dụ: hệ thống + công ty + năm + ledger + chứng từ + dòng nguồn. Một dòng đóng góp không đại diện toàn bộ chứng từ.

Bảng ghi đơn vị **triệu VND**, số dương là tăng phải thu, số âm là giảm phải thu:

| Mã dòng | Công ty | Năm | Kỳ | Ledger | Khách hàng | Chứng từ | Dòng | Giá trị | Thuộc KPI? |
|---|---|---|---|---|---|---|---|---:|---|
| L1 | 1000 | 2026 | 11 | 0L | A | 1900000101 | 001 | +120 | Có |
| L2 | 1000 | 2026 | 11 | 0L | A | 1900000102 | 001 | +80 | Có |
| L3 | 1000 | 2026 | 11 | 0L | A | 1900000103 | 001 | -20 | Có |
| L4 | 1000 | 2026 | 11 | 0L | A | 1900000104 | 001 | +50 | Có |
| L5 | 1000 | 2026 | 11 | 0L | A | 1900000105 | 001 | -50 | Có |
| X1 | 2000 | 2026 | 11 | 0L | A | 1900000101 | 001 | +30 | Không: khác công ty |
| X2 | 1000 | 2025 | 11 | 0L | A | 1900000101 | 001 | +40 | Không: khác năm |
| X3 | 1000 | 2026 | 12 | 0L | A | 1900000106 | 001 | +15 | Không: khác khoảng ngày |
| X4 | 1000 | 2026 | 11 | 2L | A | 1900000101 | 001 | +120 | Không: khác ledger |
| X5 | 1000 | 2026 | 11 | 0L | B | 1900000107 | 001 | +25 | Không: khác khách hàng |

Trong fixture, các dòng kỳ 11 có ngày hạch toán thuộc tháng 11 tương ứng năm của dòng; X3 có ngày hạch toán `2026-12-01`. L5 là dòng đảo của L4. L3 là khoản giảm phải thu độc lập, không phải dòng đảo của L1 hay L2.

### 7.2. Tính kết quả cần đạt

```text
Tập đóng góp kỳ vọng S = {L1, L2, L3, L4, L5}
Tổng dương = 120 + 80 + 50 = 250 triệu VND
Tổng âm   = -20 - 50 = -70 triệu VND
KPI       = 250 - 70 = 180 triệu VND
Số dòng đóng góp = 5
Số chứng từ phân biệt theo khóa đầy đủ = 5
```

Một hồ sơ nghiệm thu tốt giữ cả tổng, tổng dương, tổng âm, số dòng, tập khóa và thước đo. Chỉ lưu “180 triệu” là chưa đủ.

### 7.3. Chặng KPI → danh sách đóng góp

Trong thiết kế đào tạo, đích danh sách phải hỗ trợ đúng ngữ cảnh này:

| Yêu cầu gửi | Giá trị | Kết quả cần quan sát |
|---|---|---|
| Công ty | 1000 | Không có X1 |
| Năm tài chính | 2026 | Không có X2 |
| Khoảng ngày hạch toán | Toàn tháng 11/2026 | Không có X3 |
| Ledger | 0L | Không có X4 |
| Khách hàng | A | Không có X5 |
| Loại số tiền | Phát sinh phải thu có dấu, VND | Tổng 180, không đổi sang số dư còn mở |
| Ngữ cảnh thời điểm | T0 hoặc ảnh chụp tương đương đã xác nhận | Không trộn thay đổi sau T0 vào phép đối chiếu cố định |

Sau khi mở, không chỉ nhìn những ô bộ lọc đang hiển thị. Kiểm tra tập kết quả: đúng năm dòng, không trùng khóa nguồn, không có X1–X5 và các tổng đúng.

Nếu đích chuẩn chỉ cung cấp dữ liệu hiện tại, không nhận snapshot T0, phải ghi rõ điều đó. Không giả vờ truyền `SourceSnapshotId` sẽ khiến SAP đọc lại trạng thái lịch sử. Có thể đối chiếu bằng bản dữ liệu kiểm thử cố định hoặc truy vấn cùng thời điểm, rồi phân tích riêng thay đổi phát sinh.

### 7.4. Chặng một dòng → chứng từ

Chọn L1 và mở chứng từ với khóa:

```text
Hệ thống đã xác minh: S4_TRAINING
CompanyCode: "1000"
FiscalYear: "2026"
AccountingDocument: "1900000101"
Tiêu điểm nguồn: ledger "0L", dòng "001"
```

Ứng dụng đích phải hiển thị đúng công ty 1000, năm 2026 và số 1900000101. X1 và X2 có cùng số chứng từ nhưng không phải đối tượng được chọn. Nếu ứng dụng không hỗ trợ đưa tiêu điểm đến dòng nguồn, vẫn có thể mở đúng đầu chứng từ và để người dùng xem dòng theo hướng dẫn; phải công khai giới hạn đó.

Trong chứng từ giả lập của L1 có dòng phải thu `+120` và dòng đối ứng `-120` triệu VND. Tổng toàn chứng từ bằng 0 theo tập dòng cân bằng của ví dụ. Điều này không mâu thuẫn với L1 đóng góp +120 vào KPI phải thu, vì KPI chỉ lấy các dòng thuộc phạm vi phải thu. Không cộng toàn bộ dòng đầu chứng từ rồi yêu cầu bằng giá trị đóng góp của một dòng.

### 7.5. Tổng bằng nhau vẫn có thể sai

Ba lỗi đặc biệt quan trọng:

1. **Bỏ cả L4 và L5:** danh sách còn L1, L2, L3, tổng vẫn bằng 180. Nhưng thiếu hai chứng từ thuộc phạm vi, mất dấu vết đảo và số dòng chỉ còn 3. Ca kiểm thử phải thất bại.
2. **Nhân đôi L1 do join một-nhiều:** tổng thành 300, số dòng thành 6. Sửa intent không khắc phục được join sai; phải xử lý lớp dữ liệu và khóa grain.
3. **Bỏ lọc ledger, đưa thêm X4:** tổng cũng thành 300 và số dòng cũng thành 6, nhưng nguyên nhân khác lỗi thứ hai. Tập khóa có ledger giúp phân biệt hai lỗi.

Điều kiện đối chiếu tập dòng:

```text
missing = expectedKeys - actualKeys
unexpected = actualKeys - expectedKeys
PASS về tập dòng khi missing rỗng và unexpected rỗng
PASS về duy nhất khi không có khóa nguồn xuất hiện nhiều lần ngoài thiết kế
```

So sánh tập khóa không phát hiện được mọi lỗi số tiền; vẫn phải so số tiền và đơn vị theo từng khóa. Ngược lại, tổng và số dòng bằng nhau không bảo đảm tập khóa bằng nhau.

### 7.6. Khi chứng từ thay đổi sau T0

Giả sử lúc `08:03+07:00` có thêm L6, công ty 1000, năm 2026, ledger 0L, khách hàng A, hạch toán ngày `2026-11-30`, giá trị +10 triệu. L6 được tạo sau T0 và chưa có trong ảnh chụp KPI.

Lúc `08:05+07:00`, đích đọc dữ liệu hiện tại có thể trả sáu dòng và tổng 190 triệu. Chênh 10 triệu chưa chứng minh mất tham số điều hướng. Cần kiểm tra thời điểm dữ liệu, dấu thời gian phát sinh và bộ lọc có hiệu lực. Ghi cầu nối:

```text
180 tại T0 + 10 phát sinh sau T0 = 190 hiện tại
```

Nếu báo cáo nguồn chỉ có dữ liệu sao chép đến một watermark cũ, giữ thông tin watermark trong hồ sơ đối chiếu và cho người dùng biết giới hạn độ mới. Không nâng quyền, bỏ lọc hay xóa dòng mới để làm hai màn hình “khớp”.

### 7.7. Sản phẩm bàn giao và lý do thiết kế

Với U-A1000 và fixture T0, bộ hợp đồng ở mục 3 được cụ thể hóa thành phiếu nghiệm thu sau. Đây là **kết quả kỳ vọng của dữ liệu giả lập**, không phải biên bản đã chạy trên một tenant thật. Ngữ cảnh công ty 1000, năm 2026, ledger 0L, khách hàng A, ngày hạch toán tháng 11 và VND phải hiện diện trong hồ sơ ở cả nơi gửi và nơi nhận.

| Bước đầu-cuối | Đầu vào/thao tác | Đầu ra phải ghi nhận | Điều kiện đạt |
|---|---|---|---|
| 1. Chốt phạm vi nguồn | U-A1000, measure phát sinh phải thu có dấu, snapshot T0 | KPI 180 triệu VND; bộ lọc và định danh T0 ở mục 7.1 | Đúng measure và thời điểm, không dùng số dư còn mở |
| 2. Mở danh sách đóng góp | Điều hướng theo hợp đồng `AR_FLOW_TO_CONTRIBUTIONS_V1` qua đích đào tạo đã xác minh hỗ trợ | L1–L5; dương 250, âm -70; 5 dòng và 5 khóa duy nhất | Không thiếu/thừa khóa, không có X1–X5; số tiền từng khóa khớp |
| 3. Mở L1 | Điều hướng theo `CONTRIBUTION_TO_ACCOUNTING_DOCUMENT_V1` với khóa từ L1 | `S4_TRAINING / 1000 / 2026 / 1900000101`; dòng phải thu +120 triệu | Đúng danh tính; không nhầm X1/X2; chỉ cam kết focus dòng nếu đích hỗ trợ |
| 4. Quay lại báo cáo | Đóng chứng từ hoặc quay lại theo thao tác được hỗ trợ | Phạm vi tháng 11, công ty 1000 và khách hàng A được khôi phục theo cam kết | Nếu số liệu được làm mới, thông báo rõ và không ghi đó là đối chiếu T0 |

Ba lựa chọn thiết kế cần giải thích khi bàn giao:

1. **Tách hợp đồng tập dòng và hợp đồng chứng từ:** KPI có nhiều chứng từ, còn thao tác mở một chứng từ cần một khóa xác định. Tách hai chặng tránh chọn tùy tiện dòng đầu và cho phép nghiệm thu riêng grain tổng hợp, grain dòng và danh tính đầu chứng từ.
2. **Giữ khóa đầy đủ bên cạnh thước đo có dấu:** X1/X2 trùng số chứng từ với L1, còn L4/L5 triệt tiêu nhau. Vì vậy, chỉ tổng và nhãn hiển thị không phát hiện mở nhầm đối tượng hay thiếu lịch sử đảo; tập khóa cùng giá trị từng dòng mới tạo được bằng chứng truy vết.
3. **Không đồng nhất snapshot với dữ liệu hiện tại, cũng không đồng nhất quyền tổng với quyền chi tiết:** T0 và ma trận người dùng là thành phần của hồ sơ nghiệm thu. Thiết kế này giải thích được chênh 180→190 do L6 mà không bỏ lọc, đồng thời không biến quyền xem tổng thành quyền đọc chứng từ.

Các nhánh ngoại lệ phải giữ trong cùng hồ sơ: **Given** thiếu FiscalYear, **When** chọn mở L1, **Then** dừng, không đoán năm từ mặc định và chưa kết luận chặng mở chứng từ thành công. **Given** đích chỉ đọc hiện tại tại 08:05, **When** có L6 sau T0, **Then** ghi 190 và cầu nối +10, chưa kết luận đạt đối chiếu T0. **Given** U-SUM không được đọc chi tiết, **When** yêu cầu mở chứng từ kể cả qua intent trực tiếp, **Then** từ chối mà không trả khóa/dòng trái phép. Ca kiểm thử ngoại lệ đạt khi hệ thống xử lý đúng hành vi dự kiến này, không phải khi mọi đường dẫn đều mở được.

## 8. Quyền và dữ liệu nhạy cảm trong điều hướng

### 8.1. Điều hướng không cấp thêm quyền

Phải phân biệt quyền xem KPI, quyền mở ứng dụng đích và quyền đọc chứng từ. Có tile/catalog phù hợp chưa chứng minh backend cho phép đọc toàn bộ dữ liệu. Ngược lại, nhìn thấy một tổng đã được phê duyệt không có nghĩa được đọc mọi dòng tạo ra tổng đó.

Ma trận kiểm thử giả lập, tại T0 và cùng measure:

| Người dùng | Quyền KPI | Quyền chứng từ | Kỳ vọng |
|---|---|---|---|
| U-A1000 | Công ty 1000, khách hàng A, các phạm vi còn lại như fixture | Chứng từ 1000 phù hợp phạm vi được cấp | KPI 180; chi tiết L1–L5; mở được L1 |
| U-B2000 | Công ty 2000, khách hàng A | Chứng từ 2000 phù hợp phạm vi được cấp | KPI 30; chỉ X1 trong phạm vi tương ứng; không đọc L1 |
| U-SUM | Tổng hợp được phê duyệt cho 1000 và 2000, cùng năm/kỳ/ledger/khách hàng | Không được đọc chi tiết chứng từ | Có thể thấy tổng được duyệt 210; truy cập chi tiết bị từ chối, không lộ khóa/dòng |
| U-0 | Không có quyền KPI | Không có quyền chứng từ | Không trả KPI/tổng/danh sách; truy cập trực tiếp đích cũng bị từ chối |

Ma trận này là yêu cầu kiểm thử, không phải cấu hình vai trò chuẩn có sẵn trong SAP. Chỉ triển khai quyền tổng hợp U-SUM khi mô hình bảo mật thực sự cho phép tách tổng hợp khỏi chi tiết; nếu không hỗ trợ, không giả định đó là tính năng mặc định.

Khi U-B2000 sửa tham số công ty thành 1000, hệ thống vẫn phải từ chối dữ liệu 1000. Không dùng filter phía trình duyệt làm biện pháp phân quyền. Không đổi target mapping để né backend authorization.

### 8.2. Chỉ truyền thông tin cần thiết

Không truyền mật khẩu, token, dữ liệu thẻ, nội dung cá nhân hay ghi chú nhạy cảm vào tham số điều hướng. URL có thể xuất hiện trong lịch sử, ảnh chụp, log hoặc nội dung được chia sẻ. App state cũng không mặc nhiên là kho bí mật; vẫn cần kiểm soát quyền và thời hạn theo thiết kế.

SAP Fiori elements có cơ chế loại trường được đánh dấu nhạy cảm khỏi navigation context và có annotation phục vụ loại trường khỏi ngữ cảnh. Cách hỗ trợ cụ thể phải theo phiên bản và kiểu ứng dụng; đây không thay thế việc kiểm tra payload thực tế. [SAP: Navigation from an App (Outbound Navigation), mục Excluding Properties in Navigation Context](https://help.sap.com/docs/SAPUI5/fbdf2b2c05364a829185721c6ce5daa0/d782acf8bfd74107ad6a04f0361c5f62.html).

Bằng chứng kiểm thử cũng phải tiết chế: lưu khóa giả lập hoặc dữ liệu đã được phép dùng; không dán toàn bộ URL, response hay ảnh chứng từ thật vào hệ thống báo lỗi có người ngoài phạm vi được xem.

## 9. Chẩn đoán theo dấu hiệu, không sửa mò

| Dấu hiệu | Giả thuyết cần kiểm tra | Bằng chứng nên lấy | Cách xử lý đúng hướng |
|---|---|---|---|
| Không có đích phù hợp | Sai intent, thiếu target mapping, thiết bị hoặc quyền nội dung | Intent đã gửi, cấu hình liên quan cho đúng user | Sửa ánh xạ/nội dung đúng phạm vi |
| Có đích nhưng mở danh sách rộng | Tham số bị đổi tên sai, bị bỏ hoặc đích không hỗ trợ | Ngữ cảnh gửi, ngữ cảnh nhận, truy vấn có hiệu lực | Sửa hợp đồng; không chấp nhận mất lọc im lặng |
| Mở đúng số nhưng sai chứng từ | Thiếu công ty/năm/hệ thống | Khóa đầy đủ ở nguồn và đích | Truyền khóa đủ; không bù bằng mặc định |
| Mở ứng dụng nhưng lỗi quyền khi đọc | Quyền ứng dụng và quyền dữ liệu khác nhau | Kết quả theo user, thông báo và log được phép | Xác minh quyền nghiệp vụ qua quy trình quản trị |
| Tổng đúng nhưng thiếu lịch sử đảo | Cặp +50/-50 bị loại cả hai | Tập khóa L1–L5 và số dòng | Bảo toàn định nghĩa lịch sử của measure |
| Tổng 300 thay vì 180 | Thêm ledger hoặc nhân đôi join | Khóa có ledger, số bản ghi mỗi khóa | Phân biệt lỗi lọc với lỗi mô hình |
| Kết quả đổi khi mở bằng user khác | Quyền, mặc định hoặc biến thể khác nhau | Ma trận vai trò và bộ lọc hiệu lực | So cùng phạm vi; không đòi mọi user cùng tổng |
| Chênh 10 sau vài phút | Dữ liệu hiện tại khác snapshot | T0, watermark, L6 và dấu thời gian | Lập cầu nối thời gian trước khi kết luận |
| Đích không tự tìm được dòng | Đích không hỗ trợ focus hoặc khóa dòng khác grain | Hợp đồng inbound và định danh dòng | Mở đầu chứng từ đúng, hoặc chọn đích phù hợp |

Thứ tự xử lý thực tế: tái hiện với fixture → xác minh user và môi trường → kiểm tra intent → kiểm tra tham số tại đích → so tập khóa và measure → phân tích quyền/độ mới. Không bắt đầu bằng cấp thêm quyền hoặc xóa tất cả bộ lọc.

## 10. Bộ ca nghiệm thu tối thiểu

Mỗi ca lưu: mã ca, người dùng, thời điểm, nguồn, ngữ cảnh đã gửi, đích đã phân giải, bộ lọc có hiệu lực, kết quả khóa/số liệu và kết luận. Bản chụp màn hình nên đi kèm dữ liệu kiểm chứng có cấu trúc, không thay thế nó.

| Ca | Thao tác | Kết quả kỳ vọng tại T0, trừ ca nêu thời điểm khác |
|---|---|---|
| N01 | U-A1000 mở chi tiết KPI | L1–L5; tổng 180, dương 250, âm -70; 5 khóa duy nhất |
| N02 | Chọn L1 mở chứng từ | Hệ thống đúng, công ty 1000, năm 2026, số 1900000101 |
| N03 | Thiếu FiscalYear ở chặng chứng từ | Không đoán năm hiện tại; dừng hoặc yêu cầu bổ sung hợp lệ |
| N04 | Mặc định user là 2000, nguồn truyền 1000 | Đích áp dụng 1000 theo hợp đồng hoặc báo không đáp ứng; không âm thầm đổi phạm vi |
| N05 | Bỏ cặp L4/L5 khỏi kết quả | Dù tổng 180, kiểm tra tập khóa thất bại |
| N06 | Yêu cầu nhiều công ty đến đích chỉ nhận một | Không lấy giá trị đầu tiên; chọn đích tương thích hoặc yêu cầu thu hẹp rõ ràng |
| N07 | U-B2000 cố mở khóa của L1 | Không trả dữ liệu 1000; không sửa URL để vượt quyền |
| N08 | U-0 truy cập trực tiếp intent và nguồn KPI | Không trả tổng hay chi tiết trái phép |
| N09 | Dùng khóa kiểm thử có số 0 đầu | Giá trị đến đích vẫn đúng dạng inbound; không mở đối tượng khác |
| N10 | Bật biến thể lưu hoặc mở lại ứng dụng | Kiểm tra lại phạm vi hiệu lực; không bị bộ lọc cũ ghi đè im lặng |
| N11 | Đích hiện tại có thêm L6 sau T0 | Chênh 10 được giải thích bằng thời gian; không báo PASS cho đối chiếu snapshot cố định |
| N12 | Quay lại nguồn sau khi xem chứng từ | Khôi phục ngữ cảnh đã cam kết, hoặc thông báo việc làm mới số liệu |

Với N09 có thể dùng khóa giả lập `0000000123` và xác định trước dạng inbound đích hỗ trợ. Đây là kiểm thử bảo toàn định dạng, không khẳng định mọi ứng dụng luôn nhận dạng nội bộ mười ký tự.

Tiêu chí hoàn tất không phải “12 đường dẫn đều mở”. Cần mọi ca có kết quả đúng: ca bị từ chối phải bị từ chối; ca không hỗ trợ nhiều giá trị phải không làm sai phạm vi; ca snapshot phải không đánh tráo dữ liệu hiện tại với dữ liệu lịch sử.

## Lỗi thường gặp và cách sửa

| Cách làm sai/biểu hiện | Nguyên nhân và hệ quả | Cách sửa cụ thể |
|---|---|---|
| Lấy số chứng từ đầu tiên từ KPI tổng hợp | Grain tổng chưa có một khóa đơn nhất; người dùng bị dẫn đến chứng từ không giải thích toàn bộ KPI | Mở danh sách đóng góp trước, rồi yêu cầu chọn một dòng hợp lệ |
| Chỉ truyền AccountingDocument | Số 1900000101 tồn tại ở nhiều công ty/năm; có thể mở nhầm X1 hoặc X2 | Truyền đủ công ty, năm và định tuyến nguồn; kiểm tra toàn bộ khóa tại đích |
| Coi hai trường cùng tên là cùng nghĩa | Khác loại khách hàng, ngày, tiền hoặc grain khiến đích trả tập khác | Ghi ý nghĩa và định dạng trong bảng mapping; thử X3/X5 và khóa dòng phù hợp |
| Biến nhiều công ty thành chuỗi `1000,2000` | Đích có thể hiểu là một mã hoặc bỏ điều kiện; phạm vi sai mà không báo lỗi | Chỉ dùng biểu diễn được đích hỗ trợ; nếu không, yêu cầu thu hẹp rõ ràng hoặc đổi đích |
| Dùng mặc định để bù khóa thiếu | Công ty/năm mặc định không chứng minh danh tính dòng đã chọn | Dừng khi thiếu khóa bắt buộc; lấy giá trị từ bản ghi nguồn đã xác minh |
| Chỉ nhìn URL và ô lọc hiển thị | Startup context hoặc biến thể có thể làm truy vấn thực tế khác điều dự kiến | So ngữ cảnh gửi/nhận, bộ lọc hiệu lực, truy vấn và tập kết quả trong phạm vi được phép |
| So KPI phải thu với tổng toàn chứng từ | Các dòng đối ứng có thể đưa tổng chứng từ về 0 dù dòng phải thu đóng góp +120 | So đúng tập dòng thuộc measure, dấu và đơn vị; giải thích riêng cân bằng chứng từ |
| Chỉ so tổng 180 triệu | Thiếu đồng thời L4/L5 vẫn giữ tổng; mất hai chứng từ và lịch sử đảo | So thêm số dòng, khóa duy nhất, chênh tập khóa và số tiền từng khóa |
| Thấy lỗi mở đích là cấp thêm quyền | Nhầm quyền nội dung với quyền backend; có nguy cơ lộ dữ liệu ngoài nhu cầu | Tách kiểm tra phân giải đích, nhận ngữ cảnh và đọc nghiệp vụ; ca bị từ chối đúng vẫn là đạt |
| Sao chép intent/URL giữa môi trường rồi coi là xong | Cùng intent có thể phân giải khác do kết nối, nội dung hoặc vai trò | Xác minh lại đích, hệ thống nguồn, tham số và user thử tại môi trường nhận |
| Giả định đích đọc lại được snapshot T0 | Đích hiện tại có L6 nên trả 190; dễ kết luận sai là mất bộ lọc | Ghi rõ khả năng snapshot thực tế; dùng fixture cố định hoặc lập cầu nối thời gian +10 |
| Gửi mọi thuộc tính và đính kèm toàn bộ response lỗi | Payload và hồ sơ có thể làm lộ dữ liệu nhạy cảm cho người không có quyền | Chỉ truyền allowlist cần thiết; kiểm tra annotation được framework hỗ trợ và tiết chế bằng chứng chia sẻ |

## Bài thực hành

### Bài 1: Chẩn đoán phạm vi bị sai

Dùng fixture T0, mỗi tình huống độc lập. Danh sách phải chỉ có L1–L5 nhưng có thêm đúng một dòng dưới đây:

- A: thêm X1.
- B: thêm X2.
- C: thêm X3.
- D: thêm X5.

Tính tổng thực tế từng tình huống, xác định tham số/bộ lọc có thể đang sai hoặc thiếu và nêu bằng chứng cần lấy để kết luận. Không cộng dồn bốn tình huống.

### Bài 2: Tổng và số dòng có đủ không?

Một kiểm thử trả L1, L2, L3, tổng 180 triệu. Kiểm thử thứ hai trả sáu bản ghi, tổng 300 triệu. Trong kiểm thử thứ hai chưa biết bản ghi thứ sáu là bản sao L1 hay X4.

1. Kiểm thử đầu có được chấp nhận không? Vì sao?
2. Cần kiểm tra gì để phân biệt hai nguyên nhân của kiểm thử thứ hai?
3. Đề xuất bộ bằng chứng đủ mạnh hơn tổng và số dòng.

### Bài 3: Hoàn thiện hợp đồng mở chứng từ

Một dòng gửi các giá trị:

```text
SourceSystem = S4_TRAINING
CompanyCode = 1000
FiscalYear = thiếu
AccountingDocument = 1900000101
```

Mặc định người dùng là công ty 2000 và năm 2026. Trong dữ liệu có cả L1, X1 và X2. Hãy quyết định có được mở tự động không, cách xử lý thiếu dữ kiện và kết quả cần kiểm tra sau khi bổ sung.

### Bài 4: Thiết kế kiểm thử thời gian và quyền

KPI của U-A1000 là 180 tại T0. L6 +10 được tạo lúc 08:03 như mục 7.6. Lúc 08:05, ứng dụng chứng từ/danh sách đọc dữ liệu hiện tại. U-SUM được xem tổng hợp 1000+2000 nhưng không được xem chi tiết.

1. U-A1000 có thể thấy tổng bao nhiêu ở danh sách hiện tại? Viết cầu nối.
2. Có được kết luận điều hướng sai chỉ từ chênh lệch đó không?
3. U-SUM nhấp “Xem chi tiết” thì kết quả an toàn là gì?
4. Cần bổ sung những trường nào vào hồ sơ kiểm thử để phân biệt hai vấn đề?

## Câu hỏi tự kiểm tra

1. Semantic object, action và target mapping khác nhau như thế nào?
2. Vì sao không nên chuyển trực tiếp từ một KPI tổng hợp đến chứng từ đầu tiên?
3. Một app mở được có chứng minh đã nhận đúng bộ lọc và đủ quyền dữ liệu không?
4. Khi nào phải đưa ledger vào khóa đối chiếu và khi nào không nên ép truyền ledger vào màn hình chứng từ?
5. Vì sao cùng 180 triệu chưa đủ chứng minh điều hướng đúng?
6. Đích không nhận phép loại trừ trong bộ lọc thì có được bỏ phép loại trừ để mở cho nhanh không?
7. Vì sao dòng phải thu +120 triệu có thể nằm trong chứng từ tổng các dòng bằng 0?
8. Phải làm gì nếu mặc định người dùng khác với công ty của dòng được chọn?

## Gợi ý đáp án và cách tự đối chiếu

<details>
<summary>Đáp án 4 bài thực hành</summary>

**Bài 1**

| Tình huống | Phép tính | Tổng thực tế | Phạm vi nghi bị mất |
|---|---|---:|---|
| A | 180 + 30 | 210 triệu | Công ty |
| B | 180 + 40 | 220 triệu | Năm tài chính và điều kiện ngày hạch toán |
| C | 180 + 15 | 195 triệu | Khoảng ngày hạch toán/kỳ tương ứng |
| D | 180 + 25 | 205 triệu | Khách hàng |

Đây là giả thuyết chẩn đoán dựa trên fixture, chưa phải bằng chứng duy nhất. Cần lấy bộ lọc nguồn, ngữ cảnh outbound, ngữ cảnh inbound, bộ lọc có hiệu lực và khóa dòng thừa. Riêng B: X2 ngoài cả năm tài chính 2026 lẫn khoảng ngày tháng 11/2026; chỉ bỏ FiscalYear mà vẫn giữ đúng khoảng PostingDate thì X2 vẫn bị loại. Vì vậy phải kiểm tra cả điều kiện thời gian, không kết luận mất duy nhất một tham số năm. Ví dụ C cũng có thể do ngày hạch toán bị ánh xạ nhầm sang loại ngày khác; không chỉ nhìn tổng 195 rồi kết luận chắc chắn một trường bị bỏ.

**Bài 2**

1. Không chấp nhận. Thiếu L4 và L5 dù tổng thuần đúng; chỉ có ba chứng từ thay vì năm và mất dấu vết đảo thuộc định nghĩa measure.
2. Kiểm tra đầy đủ khóa nguồn có ledger và số lần xuất hiện mỗi khóa. Nếu L1 xuất hiện hai lần với cùng khóa là dấu hiệu nhân bản. Nếu bản ghi thêm là X4 với ledger 2L thì phạm vi ledger bị mở rộng. Cần kiểm tra nguồn/join và truy vấn để xác định nguyên nhân thực sự.
3. Dùng tổng có dấu, tổng dương, tổng âm, số dòng, số khóa duy nhất, chênh tập khóa và số tiền theo khóa; lưu cả công thức, đơn vị, quyền và thời điểm dữ liệu. Với chỉ tiêu phi cộng tính, bổ sung quy tắc đối chiếu công thức tương ứng.

**Bài 3**

Không mở tự động bằng cách lấy năm mặc định. Dừng chặng mở chứng từ và yêu cầu nguồn cung cấp năm từ đúng bản ghi nghiệp vụ hoặc chuyển đến bước chọn đối tượng rõ ràng có quyền phù hợp. Không tự chọn X1 theo mặc định công ty 2000. Sau khi nguồn xác nhận L1 có năm 2026, mở và kiểm tra `S4_TRAINING / 1000 / 2026 / 1900000101`. Nếu chính nguồn không xác định được năm thì chưa đủ điều kiện kết luận mở đúng chứng từ; ca thử phát hiện thiếu khóa vẫn đạt nếu hệ thống dừng an toàn đúng kỳ vọng.

**Bài 4**

1. U-A1000 có thể thấy 190 triệu với sáu dòng trong dữ liệu hiện tại: `180 tại T0 + 10 sau T0 = 190`.
2. Không. Trước hết so bộ lọc và khóa, xác nhận L6 đúng phạm vi và được tạo sau T0. Đây có thể là khác biệt thời điểm, nhưng vẫn cần chứng minh bằng dữ liệu chứ không viện cớ “cache”.
3. Từ chối hoặc không cung cấp thao tác chi tiết theo thiết kế; truy cập trực tiếp cũng không được trả dòng/khóa chứng từ trái phép. Không nâng quyền vì U-SUM đã thấy tổng được duyệt.
4. Lưu user/role đã thử, phạm vi quyền, T0/watermark nguồn, thời điểm mở đích, khóa và dấu thời gian L6, bộ lọc hiệu lực, measure và kết quả từ chối đọc. Tách kết luận về quyền khỏi kết luận về độ mới.

</details>

<details>
<summary>Đáp án 8 câu hỏi tự kiểm tra</summary>

1. Semantic object biểu thị đối tượng; action biểu thị hành động; cặp này là intent. Target mapping gắn intent với đích và cấu hình liên quan trong triển khai.
2. KPI tổng hợp có nhiều chứng từ nên chưa có một khóa đơn nhất. Cần danh sách đóng góp hoặc thao tác lựa chọn có ý nghĩa.
3. Không. Mở ứng dụng, nhận bộ lọc và đọc dữ liệu là ba tầng cần kiểm thử riêng.
4. Khi grain nguồn phân biệt ledger, phải có ledger trong khóa đối chiếu để không gộp/nhân các dòng giữa sổ. Chỉ truyền ledger làm tham số focus nếu đích công bố hỗ trợ; mở đầu chứng từ không tự bảo đảm focus đúng ledger/dòng.
5. Thiếu cặp +50/-50 vẫn giữ 180. Hoán đổi dòng, nhân bản hoặc sai số bù nhau cũng có thể giữ tổng. Phải đối chiếu tập khóa và giá trị tương ứng.
6. Không. Chọn đích tương thích, thu hẹp rõ ràng sau lựa chọn của người dùng hoặc thông báo không hỗ trợ; không âm thầm mở rộng phạm vi.
7. KPI chỉ lấy dòng phải thu +120. Chứng từ còn dòng đối ứng -120; tổng các dòng cân bằng không phải measure phải thu.
8. Giữ khóa từ dòng được chọn theo hợp đồng và kiểm tra phạm vi thực tế. Không dùng mặc định để đổi danh tính; nếu đích không đáp ứng, dừng với lỗi rõ ràng.

</details>

## Checklist nghiệm thu điều hướng

- [ ] Đã mô tả cú nhấp mở tập dòng hay mở một chứng từ, không lấy tùy tiện bản ghi đầu.
- [ ] Đã xác minh sản phẩm, phiên bản, ứng dụng đích và inbound intent thực tế; không đoán app ID.
- [ ] Có hợp đồng riêng cho KPI → chi tiết và dòng → chứng từ.
- [ ] Khóa gồm đủ hệ thống, công ty, năm, số chứng từ và các thành phần grain cần thiết.
- [ ] Tên trường, định dạng mã, số 0 đầu và quy tắc chuyển đổi đã được kiểm thử.
- [ ] Bộ lọc nhiều giá trị, khoảng, loại trừ và trường không hỗ trợ có chính sách rõ ràng.
- [ ] Đã phân biệt tham số truy vấn, filter, khóa đối tượng và metadata đối chiếu.
- [ ] Ngữ nghĩa ngày, năm tài chính, measure, tiền tệ và dấu được giữ nhất quán.
- [ ] Mặc định người dùng và biến thể lưu không làm đổi phạm vi im lặng.
- [ ] Có bằng chứng bộ lọc hiệu lực và tập khóa, không chỉ ảnh URL hoặc tổng.
- [ ] Đã thử khóa trùng số chứng từ ở công ty/năm khác và thử mất cặp đảo bù nhau.
- [ ] Có ca từ chối cho người thiếu quyền và thử truy cập trực tiếp đích.
- [ ] Payload và hồ sơ kiểm thử không làm lộ dữ liệu nhạy cảm ngoài phạm vi.
- [ ] Đã ghi T0/watermark và giải thích khác biệt dữ liệu hiện tại nếu đích không đọc snapshot.
- [ ] Đã kiểm tra quay lại báo cáo, môi trường nhận thay đổi và giới hạn focus vào dòng.

## Tài liệu tham khảo

Các tài liệu sau phục vụ khái niệm và điểm cấu hình cụ thể. Luôn chọn đúng phiên bản tương ứng hệ thống; tài liệu cũ về Launchpad Designer không thay thế tài liệu quản trị của mọi SAP Cloud tenant.

1. [SAP Fiori Launchpad — Configuring Target Mappings with the Launchpad Designer, SAP S/4HANA 2023](https://help.sap.com/docs/SAP_S4HANA_ON-PREMISE/ac319d8fa4ea4624b40a58d23e3c4627/33daedef95454af68903ef1238aa0373.html?locale=en-US&state=PRODUCTION&version=2023.000): intent và ánh xạ đích trong bối cảnh công cụ được mô tả.
2. [SAP Fiori Launchpad — Maintaining Parameters, ABAP Platform](https://help.sap.com/docs/ABAP_PLATFORM_NEW/a7b390faab1140c087b8926571e942b7/ca1593cc9dc34c3fa302887312a9def1.html?locale=en-US&state=PRODUCTION&version=202510.002): tham số bắt buộc/tùy chọn, mặc định, đổi tên và tham số bổ sung.
3. [Manage KPIs and Reports — Creating Generic Report Applications](https://help.sap.com/docs/SAP_S4HANA_CLOUD/a630d57fc5004c6383e7a81efee7a8bb/5c9d216318ed4b3d9b083f69119c3225.html): phần Navigation và Target Mapping của loại báo cáo tương ứng.
4. [SAP Fiori Launchpad — Selection Variants](https://help.sap.com/docs/ABAP_PLATFORM_NEW/a7b390faab1140c087b8926571e942b7/6dbcc74e162b40a38bb64a2b56d4d6fd.html?locale=en-US): ngữ cảnh lựa chọn phức tạp, select options và ranges.
5. [SAPUI5 — Navigation from an App (Outbound Navigation), phiên bản 1.145](https://help.sap.com/docs/SAPUI5/b2f662dd9d7a4ec680056733050b4d34/c35fa60228f44317a68afe661e945754.html?version=1.145): liên kết/nút intent-based và semantic context.
6. [SAPUI5 — Configuring Default Filter Values, phiên bản 1.145](https://help.sap.com/docs/SAPUI5/b2f662dd9d7a4ec680056733050b4d34/f27ad7bc1f9c4b0d947b1fb18c37e94c.html?version=1.145): mặc định bộ lọc và tác động của navigation context.
7. [SAP S/4HANA Cloud — Accounting Document, I_AccountingDocumentStdVH](https://help.sap.com/docs/SAP_S4HANA_CLOUD/c0c54048d35849128be8e872df5bea6d/deb6481153924d84845189c6827f68a4.html): các thuộc tính tra cứu chứng từ, đặc biệt công ty, năm và số chứng từ; chỉ dùng view theo mục đích được hỗ trợ.
8. [SAPUI5 — Navigation from an App, Excluding Properties in Navigation Context](https://help.sap.com/docs/SAPUI5/fbdf2b2c05364a829185721c6ce5daa0/d782acf8bfd74107ad6a04f0361c5f62.html): loại trường nhạy cảm khỏi ngữ cảnh theo khả năng framework.
9. [SAP NetWeaver — Developing Navigation to Another SAP Fiori App](https://help.sap.com/docs/SAP_NETWEAVER_750/cc1c7615ee2f4a699a9272453379006c/3a35ab684174415899c98da4931bd6c1.html): điều kiện phân giải đích theo intent, tham số, người dùng và thiết bị.
