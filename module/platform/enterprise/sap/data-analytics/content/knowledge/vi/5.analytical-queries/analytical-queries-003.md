# Đặt biến công ty, kỳ và trạng thái chứng từ

> Trọng tâm bài học là biến một yêu cầu như “doanh thu tháng 11 của hai công ty, chỉ lấy chứng từ đã ghi sổ” thành tập điều kiện có thể chạy lại và đối chiếu tới từng khóa nguồn. Nguyên tắc cốt lõi là kiểm giá trị thực sự có hiệu lực trong một lần chạy, không suy phạm vi dữ liệu từ tên biến, giá trị mặc định hay một số tổng tình cờ khớp.

## Mục tiêu học tập

- Đặc tả biến công ty bằng mã, toán tử, số lượng giá trị, điều kiện bắt buộc và quan hệ với phạm vi được cấp quyền.
- Chọn ngày hoặc bộ năm tài chính, kỳ và biến thể năm tài chính phù hợp với chỉ tiêu cần kiểm chứng.
- Tách trạng thái ghi sổ, đảo, bù trừ và trạng thái của chính query trước khi thiết kế bộ lọc chứng từ.
- Lập hồ sơ giá trị đầu vào và điều kiện hữu hiệu của một run, gồm cả default, derivation và bộ lọc từ consumer.
- Tính tập khóa, số dòng và số tiền kỳ vọng theo từng người dùng, rồi thiết kế các ca kiểm tra biên và ngoại lệ.

## 1. Biến đầu vào là một hợp đồng phạm vi

Một query có thể nhận Company Code, Fiscal Year và Fiscal Period nhưng vẫn trả lời sai câu hỏi. Chẳng hạn, người thiết kế chọn năm 2026, kỳ 011, nhưng measure thực tế là số dư cuối kỳ thay vì phát sinh doanh thu; hoặc công ty đúng nhưng biến thể năm tài chính không đúng với nguồn. Giao diện nhập đủ không thay thế việc chốt ngữ nghĩa.

Sản phẩm cần bàn giao của bài này là **hồ sơ biến và bộ kiểm chứng cho một query**, không phải ảnh màn hình ba ô đã điền. Hồ sơ phải trả lời được:

1. Biến nào giới hạn dữ liệu nào, ở lớp nào và trước hay sau phép tính nào?
2. Khi người dùng bỏ trống, nhập nhiều giá trị hoặc chọn sai tổ hợp thì hệ thống phải làm gì?
3. Giá trị cuối cùng đến từ người nhập, default, derivation, variant hay ngữ cảnh điều hướng?
4. Tập nguồn nào được dùng làm tham chiếu cho đúng tài khoản thử?
5. Số tổng, subtotal, tập khóa và ngoại lệ mong đợi là gì?

Ví dụ “doanh thu” trong bài được quy ước là **phát sinh trên các dòng tài khoản doanh thu đã ghi sổ trong kỳ tài chính**, không phải tiền thu, giá trị Billing đang chờ chuyển FI hay công nợ còn mở. Quy ước này là của bộ dữ liệu học tập. Khi triển khai, chủ chỉ tiêu phải xác nhận quy tắc của doanh nghiệp.

| Thành phần hợp đồng | Cần ghi cụ thể | Không được thay bằng |
|---|---|---|
| Công ty | Mã công ty nguồn, danh sách include/exclude, danh tính người chạy | Tên “Công ty miền Bắc” không có mã |
| Thời gian | Trường ngày hoặc bộ fiscal variant/year/period, hai biên, kỳ đặc biệt | Một nhãn “tháng 11” |
| Trạng thái | Đối tượng nghiệp vụ và trường nguồn; quy tắc chọn, giữ, loại | Một cột chung `Status = Active` |
| Chỉ tiêu | Grain, tài khoản, ledger, tiền tệ, quy tắc dấu | Chọn một amount field vì thấy có số |
| Lần chạy | Query/provider/version, đầu vào hữu hiệu, người dùng, mốc nguồn | Tên variant hoặc ảnh màn hình không có run ID |
| Nghiệm thu | Khóa, số dòng, A/B/total, ca từ chối và bằng chứng | Chỉ so một ô tổng |

## 2. Đặt biến công ty mà không nhầm với phân quyền

### 2.1. Xác định đúng trường và miền giá trị

Company Code là chiều tổ chức kế toán. Nó không đồng nghĩa với Sales Organization, Controlling Area hay Profit Center. Một query có nhiều trường mang nghĩa “công ty” phải ghi rõ đang dùng trường của fact, công ty nguồn, công ty đối tác hay thuộc tính lấy từ một association.

Phiếu biến cần có tên kỹ thuật thực tế, nhãn, kiểu dữ liệu và cách hiển thị mã. Không chuyển chuỗi `0010` thành số `10` chỉ để tiện so sánh. Nếu nguồn chứa nhiều hệ hoặc client, mã công ty phải được hiểu trong ngữ cảnh đó; không coi `1000` của hai nguồn là cùng một đơn vị chỉ vì mã giống nhau.

| Quyết định | Ví dụ đã chốt cho một query | Bằng chứng cần có |
|---|---|---|
| Trường nguồn | Company Code của dòng FI thuộc đúng provider được chọn | Metadata và một khóa dòng truy về nguồn |
| Đầu vào | Cho chọn nhiều mã đơn; không cho khoảng mã nếu chưa có nhu cầu | Cấu hình biến và request thử |
| Mặc định | Gợi ý `1000`; không coi là phạm vi cố định | Run bỏ trống và run đổi sang `2000` |
| Bắt buộc | Chặn chạy khi chưa có lựa chọn hợp lệ theo hợp đồng | Thông báo và trạng thái run, không tái dùng số cũ |
| Mã ngoài danh mục | Báo đầu vào không hợp lệ hoặc hành vi đã chốt của consumer | Ca thử với mã không tồn tại |
| Mã ngoài quyền | Không mở quyền; kiểm phản hồi đúng thiết kế | Tài khoản giới hạn, kết quả chi tiết và tổng |

### 2.2. Phân biệt single, nhiều giá trị và khoảng

Khi công cụ hỗ trợ, điều kiện `1000 OR 2000` khác một khoảng `1000..2000`. Khoảng có thể bao gồm các công ty ở giữa đang tồn tại trong hệ. Với dữ liệu thử có `1000`, `1500`, `2000`, hai mã đơn không được âm thầm biến thành ba mã.

Mọi include/exclude phải có ngữ nghĩa được thống nhất. Ví dụ hợp đồng cho phép include `{1000, 1500, 2000}` rồi exclude `{1500}` thì tập lựa chọn là `{1000, 2000}`. Không giữ một ảnh màn hình chỉ hiện giá trị đầu `1000` rồi kết luận các dòng selection khác không có hiệu lực.

Trong CDS analytical query, filter annotations có thể định hình loại nhập và tính bắt buộc ở framework tiêu thụ. SAP cũng có các biến dạng khoảng, lựa chọn và suy dẫn. Tuy nhiên, biểu diễn kỹ thuật, tên điều khiển và hành vi của consumer phụ thuộc release. Không sao chép annotation từ một hệ khác rồi coi UI hiện tại chắc chắn hoạt động tương đương. Bài này đặc tả hành vi cần thử; không đưa một bộ mã annotation làm cấu hình dùng chung cho mọi hệ.

### 2.3. Bộ lọc không cấp quyền

Có thể dùng mô hình suy luận sau để lập expected, nhưng phải xác minh thực tế trên đúng đường tiêu thụ:

```text
Tập trả về dự kiến
  = dữ liệu thuộc nguồn và định nghĩa query
  ∩ lựa chọn công ty có hiệu lực
  ∩ giới hạn thời gian/trạng thái có hiệu lực
  ∩ phạm vi dữ liệu tài khoản được phép đọc
```

Đây không phải công thức mô tả mọi chi tiết cài đặt SAP. Nó nhắc rằng chọn `2000` không cấp thêm quyền đọc `2000`; đồng thời một role rộng khác có thể làm quyền hữu hiệu rộng hơn người kiểm thử tưởng. Phải xem toàn bộ quyền được cấp qua các role liên quan và kiểm lại ở runtime.

SAP S/4HANA Cloud Public Edition phân biệt các access category như Read và Value Help. Thấy mã trong value help không tự chứng minh được quyền đọc fact; không thấy mã cũng chưa chứng minh rằng mọi đường truy cập đã bị chặn. Dùng đúng danh tính thử ở query, màn hình tổng, drill, export và ứng dụng đích trong phạm vi được duyệt.

## 3. Đặt kỳ với đủ ngữ cảnh thời gian

### 3.1. Chọn một trục chính cho chỉ tiêu

Trước khi tạo biến, chọn rõ một trong các cách dưới đây. Nếu query hỗ trợ nhiều cách, cần quy tắc tương thích hoặc chặn đầu vào mâu thuẫn.

| Trục lựa chọn | Trả lời được câu hỏi | Những gì phải bổ sung |
|---|---|---|
| Posting Date từ ngày đến ngày | Phát sinh được hạch toán trong khoảng ngày | Ledger, account, timezone nếu trường là timestamp, mốc nguồn |
| Document Date từ ngày đến ngày | Chứng từ mang ngày nghiệp vụ trong khoảng | Không gọi là phát sinh theo kỳ hạch toán nếu chưa chuyển đổi định nghĩa |
| Fiscal Year + Fiscal Period | Phát sinh theo kỳ tài chính được chỉ định | Fiscal Year Variant và quy tắc kỳ đặc biệt |
| Fiscal Year Period kết hợp | Kỳ tài chính dưới dạng trường kết hợp | Định dạng thực tế, variant, quy tắc đầu-cuối và dữ liệu nguồn |
| Key Date | Trạng thái tại một mốc, chẳng hạn công nợ còn mở tại ngày chốt | Logic trạng thái lịch sử, không chỉ điều kiện ngày của posting |

Trong case chính, công ty `1000` và `2000` đều dùng biến thể `K4` theo **giả định đã công bố của bộ mẫu**; kỳ 011 năm 2026 được dùng để chọn phát sinh tháng 11. Không suy từ mã `K4` trong ví dụ rằng mọi khách hàng dùng cùng cấu hình hoặc mọi trường kỳ đều có dạng giống nhau.

### 3.2. Luôn mang năm cùng kỳ

Chỉ lọc `Fiscal Period = 011` có thể lấy cả 2025 và 2026. Chỉ lọc năm 2026 lại có thể lấy kỳ 010, 011, 012 và kỳ đặc biệt. Dùng danh tính thời gian đủ để loại được dữ liệu gần giống nhưng sai phạm vi.

Nếu công ty có fiscal variant khác nhau, phải chọn cách xử lý đã được chủ báo cáo xác nhận:

- Chia các run theo từng variant và đối chiếu riêng.
- Chọn cùng khoảng ngày lịch rồi ánh xạ sang kỳ của từng công ty bằng cơ chế đã xác minh.
- Dùng một chiều kỳ báo cáo quản trị chung với bảng ánh xạ có phiên bản, nếu đó chính là định nghĩa được duyệt.

Không lấy `011` của hai lịch khác nhau làm cùng tháng chỉ vì giao diện hiển thị cùng ba chữ số. Tài liệu SAP về `F_FsclYearPeriodByFsclPeriod` nêu tổ hợp đầu vào gồm năm, kỳ và biến thể. Khi có derivation tương ứng trong môi trường được hỗ trợ, vẫn phải lưu đầu vào và đầu ra thực tế, không chỉ tên hàm.

### 3.3. Quy định biên và kỳ đặc biệt

Một khoảng Posting Date có hai đầu inclusive cần thử dòng đúng ngày đầu và ngày cuối, rồi hai dòng ngay ngoài biên. Nếu trường nguồn là timestamp, dùng quy tắc thời gian rõ ràng thay vì coi `2026-11-30 00:00:00` là toàn bộ ngày 30/11.

Với kỳ đặc biệt, ngày hạch toán có thể không đủ để phân biệt kỳ thông thường cuối năm và một kỳ điều chỉnh. Chọn “tháng 12” bằng ngày khác với chọn “kỳ 012” có chủ ý loại các kỳ đặc biệt. Cần dựa vào fiscal period được lưu và quy tắc của hệ; không tự quy đổi `013` thành tháng 1 năm sau.

### 3.4. Ngày tương đối và so sánh nhiều kỳ

Biến mặc định “kỳ hiện tại” giúp thao tác nhanh nhưng không tự tạo báo cáo tái lập. Ghi lại ngày tham chiếu, thời điểm chạy, variant, kết quả derivation và quyền sửa. Khi chạy lại vào tháng sau, cùng variant có thể tạo lựa chọn khác.

Một bộ lọc query toàn cục cũng khác hạn chế riêng của measure. Nếu cần hai cột “kỳ 011” và “kỳ 010”, nhưng global filter chỉ giữ kỳ 011, cột kỳ 010 có thể không còn dữ liệu để tính. Không chữa bằng cách tự ghi 0 hoặc cho rằng kỳ trước không có doanh thu. Chủ query phải chọn phạm vi đầu vào tương thích với thiết kế measure và kiểm cả từng cột lẫn total. Khả năng bỏ qua một số filter của measure chỉ được dùng khi đúng release, consumer và yêu cầu đã được chứng minh.

## 4. Trạng thái chứng từ không phải một biến chung duy nhất

### 4.1. Tách các trục có nghĩa khác nhau

| Trục | Câu hỏi cần trả lời | Sai lầm cần tránh |
|---|---|---|
| Ghi sổ FI | Đã có dòng actual được ghi nhận hay còn parked/chờ xử lý? | Cộng mọi số có trong worklist vào actual |
| Billing chuyển FI | Chứng từ bán hàng đã tạo/được chuyển sang kế toán chưa? | Dùng trạng thái Billing thay cho toàn bộ trạng thái dòng FI |
| Đảo | Dòng này đảo dòng khác hay đã bị một chứng từ khác đảo? | Gộp `IsReversal` và `IsReversed` thành một cờ “không hợp lệ” |
| Bù trừ | Khoản mục còn mở ở ngày nào, đã cleared lúc nào? | Chỉ lấy dòng còn mở hiện tại để tính doanh thu phát sinh |
| Phê duyệt/workflow | Đã được duyệt ở quy trình nào? | Cho rằng approval luôn đồng nghĩa posted |
| Tình trạng nạp | Dòng đã đến đích, batch đủ hay chưa? | Xem load thành công là bằng chứng chứng từ hợp lệ |
| Vòng đời query | Draft, published hoặc trạng thái triển khai của query | Dùng query Published làm điều kiện chọn chứng từ Posted |

Các tên trường như `IsReversal`, `IsReversed`, `IsCleared` hoặc Journal Entry Type xuất hiện trong những API/CDS SAP cụ thể. Đây là bằng chứng để tra cứu đúng đối tượng, không phải cam kết mọi cube đã chọn đều có đủ các trường và cùng giá trị mã. Hồ sơ phải chỉ ra field thực tế, data element/codelist hoặc mô tả chính thức, nơi mapping và người xác nhận.

### 4.2. Posted là điều kiện của chỉ tiêu, không phải chữ trên màn hình

Đối với chỉ tiêu actual FI của bài, chỉ các dòng đã ghi sổ hợp lệ mới được tính. Parked và Billing chưa chuyển FI được giữ trong hai worklist riêng nếu người dùng cần theo dõi. Không trộn chúng vào doanh thu đã ghi nhận.

Tài liệu SAP về Park Documents phân biệt việc lưu parked với cập nhật số phát sinh kế toán. Tuy nhiên, không vì vậy mà cố ép mọi trạng thái của mọi ứng dụng vào hai giá trị giả định `POSTED/PARKED`. Trong bộ mẫu dưới đây, các nhãn đó là **phân loại chuẩn hóa để học**, không phải mã trạng thái SAP dùng chung. Khi nguồn chuẩn đã chỉ cung cấp posted line items, hãy ghi bằng chứng giới hạn đó thay vì thêm một biến trạng thái tưởng có nhưng không tồn tại.

### 4.3. Giữ ý nghĩa của chứng từ đảo và lịch sử

Nếu chỉ tiêu là phát sinh kỳ đã ghi sổ, một cặp +50 và −50 có thể cùng thuộc kỳ, tổng ròng 0 nhưng hai dòng vẫn có giá trị truy vết. Tự loại cả cặp vì hóa đơn “đã hủy” có thể giữ nguyên total mà phá số dòng, trace và yêu cầu giải thích.

Lọc riêng cờ “là dòng đảo” còn nguy hiểm hơn: giữ +50 nhưng bỏ −50 làm actual tăng sai 50. Nếu hai vế ở hai kỳ, không kéo vế âm về kỳ cũ hoặc xóa vế dương khỏi lịch sử chỉ để tạo một “hóa đơn hiện hành”. Một view nghiệp vụ hiện hành có thể có chính sách khác; phải đặt tên và nghiệm thu riêng, không thay ngầm phát sinh FI.

## 5. Hồ sơ biến và thứ tự thực hiện

Trong ứng dụng được hỗ trợ, quy trình thao tác có thể đi qua tab filter, user input, default hoặc derivation. Bắt đầu bằng phiên bản ứng dụng/query thực tế và tài liệu đúng release. SAP có các đời Custom Analytical Queries và Custom Analytical Queries and Services; không quy định một nút New hoặc Publish giống nhau cho mọi môi trường.

### 5.1. Mẫu phiếu thiết kế

| Biến hoặc giới hạn | Quy tắc minh họa | Ca thử tối thiểu |
|---|---|---|
| Company Code | Bắt buộc, nhiều mã đơn; mặc định gợi ý 1000; không tự thay quyền | Trống, một mã, hai mã, mã ngoài danh mục, mã ngoài quyền |
| Fiscal Year Variant | K4 cho case; không cho đổi tùy ý khi làm sai ánh xạ của công ty | Công ty/variant không tương thích phải bị chặn hoặc tách run |
| Fiscal Year | Bắt buộc, năm 2026 cho R0 | 2025 không được lẫn vào 2026 |
| Fiscal Period | Bắt buộc, kỳ 011; kỳ đặc biệt được khai báo riêng | 010/011/012/013 không lẫn nhau |
| Trạng thái actual | Chỉ posted FI; giữ đảo theo chính sách phát sinh | Parked/chưa FI/không mapping không vào actual |
| Ledger và account | Giới hạn 0L và REV đã chốt | 2L và BANK không lọt scope |
| Tiền tệ và dấu | Amount công ty VND, raw FI đổi sang revenue đúng một lần | Không dùng trị tuyệt đối hay cộng tiền thu |
| Key date nếu có | Ghi chức năng thực tế của tham số; không thay fiscal period bằng key date | Giá trị suy dẫn rỗng hoặc khác run phải được nhận diện |

### 5.2. Luồng có cổng kiểm chứng

```mermaid
flowchart TD
    A["Chốt chỉ tiêu và nguồn theo edition/release"] --> B["Lập phiếu công ty, thời gian và trạng thái"]
    B --> C["Kiểm field, codelist và khả năng input của query"]
    C --> D["Nhập hoặc suy dẫn giá trị cho run cụ thể"]
    D --> E{"Đầu vào và tổ hợp kỳ hợp lệ?"}
    E -->|Không| F["Chặn run hoặc ghi lỗi, không dùng lại số cũ"]
    E -->|Có| G["Lưu selection hữu hiệu và danh tính người chạy"]
    G --> H["Tạo tập nguồn tham chiếu cùng phạm vi quyền"]
    H --> I["So khóa, số dòng, subtotal, tiền tệ và dấu"]
    I --> J{"Đủ dữ liệu và đúng quyền?"}
    J -->|Không| K["Giữ bằng chứng, phân loại lệch và chặn nghiệm thu"]
    J -->|Có| L["Chạy ca biên, đảo, khác năm và mã ngoài quyền"]
    L --> M["Chốt hồ sơ run và người xác nhận"]
```

### 5.3. Lưu đầu vào được yêu cầu và đầu vào đã dùng

Một variant có thể được mở qua đường điều hướng đã truyền thêm Company Code. Một default có thể bị người dùng sửa. Một tham số ẩn có thể được derivation điền theo ngày hiện tại. Vì vậy, tách ít nhất ba lớp bằng chứng:

- **Thiết kế:** input được cho phép, default và logic suy dẫn đã cấu hình.
- **Run:** người dùng yêu cầu gì và request/selection thực tế dùng gì.
- **Kết quả:** query thành công hay lỗi, nguồn ở mốc nào, tập quyền và dữ liệu trả về.

Nếu framework không cho quan sát mọi giá trị, ghi rõ trường chưa chứng minh, đầu mối kiểm tra và cổng chưa được chấp nhận. Không biến suy đoán từ default thành một “actual value” trong biên bản.

## 6. Sản phẩm mẫu: doanh thu 165 với bảy khóa, không chỉ một total

### 6.1. Bối cảnh và dữ liệu kiểm soát

Nhóm tài chính cần phát sinh doanh thu đã ghi sổ kỳ 011 năm 2026 của công ty 1000 và 2000. Mẫu dùng nguồn S1/client 100, ledger 0L, fiscal variant K4, currency công ty VND. Tài khoản REV là nhóm doanh thu đã được duyệt trong tình huống. Grain tham chiếu là dòng kế toán doanh thu, không phải toàn bộ journal cân bằng.

Mọi tên query, run, mã và con số trong case là dữ liệu học tập giả định. Đơn vị cột doanh thu là **triệu VND**; raw FI của các dòng REV bằng âm giá trị đó theo hợp đồng dấu của mẫu. Các dòng parked/chưa FI/không rõ là bản ghi trong bộ kiểm soát hợp nhất để thử điều kiện loại, không khẳng định chúng có trong cùng CDS actual.

Mỗi Rxx đại diện một khóa đầy đủ, có nguồn/client, company, năm, ledger, số chứng từ và số dòng. Các nhãn Rxx chỉ làm bảng gọn, không thay khóa triển khai.

| Khóa | Công ty | Năm/kỳ | Posting Date | Document Date | Phân loại | Ledger/tài khoản | Giá trị dùng để thử |
|---|---|---|---|---|---|---|---:|
| R01 | 1000 | 2026/011 | 02/11/2026 | 01/11/2026 | Posted | 0L/REV | +100 |
| R02 | 1000 | 2026/011 | 10/11/2026 | 09/11/2026 | Posted, giảm doanh thu | 0L/REV | −20 |
| R03 | 1000 | 2026/011 | 11/11/2026 | 11/11/2026 | Posted, được R04 đảo | 0L/REV | +50 |
| R04 | 1000 | 2026/011 | 20/11/2026 | 20/11/2026 | Posted, đảo R03 | 0L/REV | −50 |
| R05 | 1000 | 2026/011 | 30/11/2026 | 01/12/2026 | Posted | 0L/REV | +10 |
| R06 | 2000 | 2026/011 | 15/11/2026 | 14/11/2026 | Posted | 0L/REV | +80 |
| R07 | 2000 | 2026/011 | 30/11/2026 | 30/11/2026 | Posted, giảm doanh thu | 0L/REV | −5 |
| R08 | 1000 | 2026/012 | 01/12/2026 | 30/11/2026 | Posted | 0L/REV | +25 |
| R09 | 1000 | 2025/011 | 20/11/2025 | 20/11/2025 | Posted | 0L/REV | +40 |
| R10 | 1000 | 2026/011 | 20/11/2026 | 20/11/2026 | Posted | 2L/REV | +12 |
| R11 | 1000 | 2026/011 dự kiến | 21/11/2026 dự kiến | 21/11/2026 | Parked, chưa actual | Worklist riêng | +30 dự kiến |
| R12 | 2000 | Chưa có kỳ FI | Chưa có FI | 22/11/2026 | Billing chờ chuyển FI | Worklist riêng | +15 dự kiến |
| R13 | 1000 | 2026/011 | 25/11/2026 | 25/11/2026 | Posted, thu tiền | 0L/BANK | +60 tiền vào |
| R14 | 1000 | 2026/011 | 26/11/2026 | 26/11/2026 | Posted nhưng client 200 | 0L/REV | +100 |
| R15 | 1000 | 2026/013 | 31/12/2026 | 31/12/2026 | Posted kỳ đặc biệt | 0L/REV | +8 |
| R16 | 2000 | 2026/011 chưa xác nhận | Chưa xác nhận | 28/11/2026 | Trạng thái chưa mapping | Hàng đợi chất lượng | +6 chưa chấp nhận |

### 6.2. Cấu hình đã đặc tả và hồ sơ run hoàn chỉnh

Query học tập `Q_REV_PERIOD` đã được nhóm kiểm thử xác minh khả năng nhận nhiều công ty, fiscal year và period trong sandbox giả định. Bản ghi sau là **đặc tả bàn giao**, không phải file cấu hình được một công cụ SAP tự động import. Các giá trị `posted_fi` hay `keep_signed_reversals` là tên chính sách nội bộ của case, không phải codelist chuẩn SAP.

```yaml
run_id: QREV-R0-UAB
query_contract_version: v1
source_context:
  system: S1
  client: '100'
  provider_identity: recorded_in_source_evidence_E01
requested_selection:
  company_codes_include: ['1000', '2000']
  company_codes_exclude: []
  fiscal_year_variant: K4
  fiscal_year: '2026'
  fiscal_period: '011'
  ledger: 0L
  account_group: REV
  document_policy: posted_fi
  reversal_policy: keep_signed_reversals
  currency_role: company_code_currency
  currency: VND
  measure: period_revenue
  sign_rule: minus_one_times_signed_FI_REV
execution_evidence:
  effective_selection: verified_against_request_E02
  user: U-AB
  authorized_companies: ['1000', '2000']
  source_state: R0
  source_read_cutoff: '2026-12-02T08:00:00+07:00'
  query_result_status: success
expected:
  key_ids: [R01, R02, R03, R04, R05, R06, R07]
  contribution_rows: 7
  unique_source_keys: 7
  revenue_million_VND: {'1000': 90, '2000': 75, TOTAL: 165}
  raw_FI_signed_million_VND: {'1000': -90, '2000': -75, TOTAL: -165}
  pending_billing_worklist_million_VND: 15
  parked_worklist_million_VND: 30
  unmapped_status_million_VND: 6
acceptance:
  business_owner: finance_metric_owner
  query_owner: analytics_owner
  permission_owner: security_owner
  evidence: [E01_source, E02_effective_selection, E03_result, E04_role_tests]
```

Các worklist 15, 30 và 6 không cộng vào 165; chúng cho biết tồn tại phần việc cần xử lý ngoài actual. “Unknown 6” không được đổi thành posted hoặc zero chỉ vì người dùng muốn một số hoàn chỉnh.

### 6.3. Tính nguồn độc lập rồi đối chiếu query

```text
1000: 100 - 20 + 50 - 50 + 10 = 90; 5 khóa
2000: 80 - 5                  = 75; 2 khóa
Tổng: 90 + 75                 = 165; 7 khóa
Raw FI signed: -90 + (-75)    = -165 triệu VND
```

R03/R04 có net 0 nhưng là hai khóa phải giữ. Dòng R05 nằm đúng ngày cuối của kỳ posting và có Document Date tháng 12; R08 cho tình huống ngược lại. Cặp này buộc nhóm kiểm thử chứng minh trục thời gian thật sự đang dùng.

| Điểm đối chiếu | Expected R0 cho U-AB | Bằng chứng đạt |
|---|---|---|
| Nguồn theo hợp đồng | R01–R07, bảy khóa, raw −165 | Selection nguồn, danh sách khóa và giá trị nguyên vẹn |
| Query theo công ty | 1000=90; 2000=75 | Tên measure, currency, dấu, biến hữu hiệu |
| Total query | 165, cùng định nghĩa với subtotal | Total không phải tổng các hàng đã phân trang thiếu |
| Đường chi tiết được phép | Bảy dòng ở grain đóng góp hoặc bridge truy vết tương đương | Không cộng lẫn tất cả dòng BANK/AR của journal |
| Parked/Billing/unknown | 30/15/6 trong các đầu ra riêng | Danh tính worklist và quyết định xử lý |
| Run status | Success của đúng run QREV-R0-UAB | Không dùng giá trị của run trước nếu lần này lỗi |

### 6.4. Ba quyết định thiết kế và lý do

1. **Năm, kỳ và variant cùng định danh thời gian.** R09 và R15 khiến việc chỉ có năm hoặc chỉ có số kỳ không thể đạt kiểm chứng. Trường fiscal period được ưu tiên cho hợp đồng chính; ngày chứng từ chỉ được dùng ở hợp đồng khác có tên và expected riêng.
2. **Trạng thái là chính sách nguồn có bằng chứng, không phải checkbox xóa mọi dòng đảo.** R03/R04 giữ lịch sử posted; R11/R12/R16 làm rõ ba lý do không được gộp vào actual. Nhóm tài chính xác nhận chính sách, chủ query ánh xạ vào field thực tế.
3. **Tập khóa và subtotal cùng total tạo bộ bằng chứng.** Một đích sai 1000=100, 2000=65 vẫn có total 165. Một đích bỏ R03/R04 cũng 165 nhưng chỉ còn năm khóa. Hai lỗi này phải bị chặn dù ô tổng đẹp.

### 6.5. Các phép thử độc lập, không cộng dồn lỗi

Mỗi dòng sau bắt đầu lại từ baseline. Không áp nhiều lỗi cùng lúc rồi dùng con số ở dòng khác làm expected.

| Ca thử | Thay đổi duy nhất | Kết quả sai hoặc expected cần phát hiện |
|---|---|---|
| YEAR | Chỉ lấy kỳ 011, không giữ năm 2026 | R09 lọt vào, total 205 thay vì 165 |
| DATE | Dùng Document Date tháng 11 thay hợp đồng posting | R05 bị loại, R08 được lấy; total 180 thay vì 165 |
| LEDGER | Giữ mọi điều kiện nhưng bỏ ledger 0L | R10 thêm 12, total 177 |
| STATUS | Giả lập lỗi gộp cả ba hàng đợi thành actual | 165+30+15+6=216; phải FAIL ngữ nghĩa và trạng thái |
| REV-ONE | Loại riêng dòng là reversal R04 | Total 215; giữ phần dương mà bỏ tác động âm |
| REV-BOTH | Bỏ cả R03/R04 | Total 165 nhưng chỉ năm khóa; FAIL truy vết |
| CLIENT | Bỏ client khỏi ngữ cảnh nguồn | R14 thêm 100, total 265 |
| PERIOD | Chỉ giữ năm 2026, bỏ period; vẫn đúng nguồn/ledger/posted/REV | R08 và R15 thêm 25+8, total 198 |
| ROLE | U-A chỉ được 1000 nhưng nhận total 165 | FAIL quyền, dù query tính tổng số học đúng |
| LATE | Nguồn có thêm R17 posted giảm 7 của 1000, kỳ 011, sau cutoff R0 | Bản mới A83/B75/tổng 158; không âm thầm ghi đè R0 |

Đối với LATE, R17 là credit memo mới có raw FI +7 triệu; dòng này không có trong bảng R0. Nếu hệ thống chỉ lưu dữ liệu hiện hành, cần giữ bằng chứng R0 độc lập và đánh dấu run mới R1. Không hứa rằng dùng lại variant tự tái tạo được trạng thái nguồn ở 08:00 ngày 2/12.

### 6.6. Expected theo danh tính và trạng thái run

| Tài khoản | Phạm vi được duyệt của mẫu | Expected với selection 1000+2000, R0 | Ca âm tính |
|---|---|---|---|
| U-A | Chỉ 1000, được chi tiết theo nhiệm vụ | Revenue 90; R01–R05 nếu đường drill được cấp | Không lộ 75,165 hoặc khóa của 2000 |
| U-B | Chỉ 2000, được chi tiết | Revenue 75; R06/R07 | Không lộ 90 hoặc dòng 1000 |
| U-AB | Hai công ty, được chi tiết | 90/75/165; bảy khóa | Không lộ ngoài nguồn, kỳ hoặc ledger |
| U-TOT | Được xem aggregate hai công ty, không được chi tiết | Total 165 và subtotal chỉ khi chính sách cấp rõ | Không cấp file dòng hay đường nguồn thay thế |
| U-0 | Không có quyền dữ liệu thuộc bài kiểm | Không có dữ liệu được bảo vệ hoặc bị từ chối đúng thiết kế | Không trình bày 165 qua total/export/cache |

Nếu consumer từ chối toàn bộ selection chứa mã ngoài quyền thay vì trả phần giao, phải lưu expected của đúng cơ chế đó trước khi chạy. Không ép mọi ứng dụng SAP có cùng phản hồi. Điểm bắt buộc là không có dữ liệu vượt quyền và không gắn nhãn “doanh thu bằng 0” cho một lỗi hoặc kết quả bị che bởi quyền.

## 7. Xử lý biến ẩn, lỗi derivation và yêu cầu nhiều kỳ

### 7.1. Hidden không có nghĩa là không quan trọng

Một biến ẩn có thể được điền tự động trước khi chạy. Nếu biến bắt buộc không được suy dẫn ra giá trị hợp lệ, phải coi run chưa tạo ra kết quả chấp nhận được; không lấy ô số còn trên màn hình làm số của run mới. Tài liệu Consumption Annotations mô tả lỗi runtime có thể xảy ra với derivation rỗng của hidden mandatory parameter/filter trong phạm vi framework tương ứng.

Biên bản cần ghi: query Q, run ID, biến bị lỗi, input đã gửi cho derivation, giá trị kỳ vọng, lỗi thực tế và người xử lý. Không yêu cầu nới quyền hoặc bỏ bộ lọc ẩn chỉ để query “chạy được”. Nếu phải sửa logic suy dẫn, giữ bản trước/sau và chạy lại cả các ca bình thường lẫn ca quyền âm tính.

### 7.2. Cùng company nhưng khác lịch

Giả sử công ty X dùng lịch tài chính lệch năm; khoảng 01–30/11/2026 ánh xạ sang một kỳ không phải 011 theo cấu hình được xác minh. Nếu báo cáo quản trị yêu cầu tháng lịch 11 cho cả X và Y, một biến `FiscalPeriod=011` dùng chung là hợp đồng sai, dù query không báo lỗi.

Không tự đổi cấu hình năm tài chính. Ghi gap về trục thời gian, chọn run riêng hoặc mapping đã duyệt, rồi đối chiếu bằng bộ ngày nguồn. Trường hợp chưa có bằng chứng mapping phải ghi **chưa đủ điều kiện so sánh**, không ghi 0 cho công ty X.

### 7.3. Hai kỳ trong một query

Xét một mini-case độc lập: kỳ 010 có actual A80/B60/tổng 140; kỳ 011 dùng actual A90/B75/tổng 165. Cần ba cột kỳ 011, kỳ 010, chênh lệch.

| Scope tính | Kỳ 011 | Kỳ 010 | Chênh lệch 011−010 | Tỷ lệ tăng nếu được yêu cầu |
|---|---:|---:|---:|---:|
| A | 90 | 80 | 10 | 12,5% |
| B | 75 | 60 | 15 | 25% |
| A+B | 165 | 140 | 25 | 25/140≈17,86% |

Phạm vi query phải cho measure hai kỳ lấy đúng tập cần thiết. Nếu outer filter chỉ còn 011, không chấp nhận cột 010=0 rồi tăng trưởng vô hạn hoặc “không áp dụng” mà không giải thích dữ liệu đã bị loại. Đồng thời không cộng hai actual thành 305 rồi gọi đó là actual kỳ 011. Hợp đồng biến và hợp đồng measure phải được nghiệm thu cùng nhau nhưng vẫn phân biệt rõ phạm vi.

## 8. Lỗi thường gặp và cách sửa

| Cách làm sai | Hệ quả trong dữ liệu hoặc vận hành | Cách sửa có thể kiểm chứng |
|---|---|---|
| Lấy nhãn công ty làm khóa | Hai đơn vị cùng tên bị gộp hoặc bỏ số 0 đầu | Dùng mã đúng miền nguồn/client; đối chiếu khóa fact |
| Đổi hai mã đơn thành khoảng 1000..2000 | Công ty 1500 có thể lọt vào | Lưu toán tử/selection lines; thử mã ở giữa |
| Coi default 1000 là điều kiện cố định | Người dùng đổi 2000 mà biên bản vẫn ghi 1000 | Lưu requested và effective selection theo run |
| Chỉ dùng kỳ 011, không có năm/variant | Lấy nhầm R09 hoặc so các lịch khác nghĩa | Đặc tả đầy đủ bộ thời gian; thử khác năm và khác lịch |
| Dùng Document Date thay Posting Date mà không đổi định nghĩa | Case trả 180 thay 165 | Ghi field ID và ca biên R05/R08, không chỉ nhãn tháng |
| Gộp parked/Billing/unknown vào posted actual | Số sai 216, chưa rõ dữ liệu nào được chấp nhận | Tách worklist và mapping field/codelist có chủ xác nhận |
| Xóa mọi dòng có liên quan đảo | Total có thể giữ 165 nhưng mất hai khóa | Giữ chính sách signed movement; so khóa và hai vế |
| Dùng filter công ty để thay phân quyền | Người dùng đọc hoặc export dữ liệu ngoài scope | Kiểm đường tiêu thụ bằng tài khoản giới hạn; không nới role để làm số khớp |
| Global filter kỳ hiện tại làm mất kỳ so sánh | Cột kỳ trước 0 do thiết kế, không phải không phát sinh | Kiểm tương thích query filter/restricted measure; tính expected từng cột |
| Run mới lỗi nhưng số cũ vẫn hiện | Công bố 165 như kết quả sau đổi biến | Gắn run ID, trạng thái thực thi và mốc dữ liệu; không nghiệm thu run lỗi |
| Key date tự đổi theo ngày hệ thống | Cùng variant khác tập nguồn, không tái lập được | Lưu đầu ra derivation; dùng giá trị cố định khi kiểm kỳ đã chốt |
| Chỉ kiểm total hoặc ảnh màn hình admin | Sai công ty, mất cặp đảo hay lộ tổng không bị phát hiện | So tập khóa, count, subtotal, tiền tệ và quyền theo từng danh tính |

## 9. Bài thực hành

### Bài 1. Đặc tả ba nhóm biến trước khi có màn hình

Doanh nghiệp cần actual FI của công ty 0010 và 0020, ledger 0L, nhóm REV, fiscal year 2026, period 011. Hai công ty dùng cùng variant đã được xác minh là V1 trong bộ bài tập. Chỉ posted, giữ phát sinh đảo có dấu; parked theo dõi riêng. Người dùng thường chỉ chọn 0010 nhưng có thể xin chọn cả hai trong phạm vi quyền. Không cho phép dùng khoảng mã.

Hãy tạo bảng đặc tả công ty/thời gian/trạng thái, ghi điều kiện bắt buộc, default, toán tử, giá trị chưa biết và người xác nhận. Đề xuất bốn ca đầu vào hoặc tổ hợp không hợp lệ có expected rõ. Không tự bịa tên field trạng thái của một CDS chưa được cung cấp.

### Bài 2. Cùng total nhưng hợp đồng có đạt không?

Nguồn R0 có năm khóa: A1 của 1000 +70; A2 của 1000 +30; A3 của 1000 −30; B1 của 2000 +60; B2 của 2000 −10, đơn vị triệu VND. Tất cả đều posted, REV, 0L, 2026/011. U-A chỉ được 1000, U-AB được cả hai. Đích T1 bỏ A2/A3 nhưng giữ total 120. Đích T2 đủ năm khóa nhưng chuyển B1 sang công ty 1000 trong dimension hiển thị; đích T3 trả 120 cho U-A.

Tính expected theo công ty, số khóa và tài khoản. Lập bảng kết luận riêng cho T1/T2/T3; nêu ít nhất một bằng chứng cần dùng để phân biệt sai dữ liệu với sai quyền. Các đích là ba ca độc lập.

### Bài 3. Chọn trục thời gian và xử lý trạng thái

Có bốn dòng REV đã ghi sổ: X1 công ty A +80, Posting Date 30/11, Document Date 29/11; X2 công ty A −20, Posting Date 01/12, Document Date 30/11; X3 công ty B +50, Posting Date 15/11, Document Date 15/11; X4 công ty A +10, Posting Date 30/11, Document Date 02/12. Thêm P1 của công ty A, parked dự kiến +25 và U1 của công ty A, trạng thái chưa mapping +7. Tất cả các giá trị trên là triệu VND; năm 2026, ledger 0L, cùng nguồn. Variant đã xác minh ánh xạ posting tháng 11 thành kỳ 011.

Lập hai bảng expected theo công ty: phát sinh posted kỳ 011 và các dòng posted có Document Date tháng 11. Ghi đầu ra riêng cho P1/U1. Chỉ ra vì sao filter “không có reversal flag” không thay được điều kiện posted và ngữ nghĩa thời gian.

### Bài 4. Derivation, mốc dữ liệu và biên bản run

Query Q có biến Fiscal Year/Period ẩn và bắt buộc, được suy từ ngày tham chiếu. Bản R0 đã công bố dùng reference date 30/11/2026, effective 2026/011, U-A thấy 90 và U-AB thấy 165. Khi mở lại ngày 03/12, log run N1 cho thấy effective 2026/012; U-AB thấy 25. Run N2 được yêu cầu tái lập 011 nhưng derivation lỗi, giao diện còn ô 25. Một posting giảm 7 của A vào kỳ 011 xuất hiện sau cutoff R0; khi chạy thành công trên dữ liệu mới N3, U-A thấy 83, U-AB thấy 158.

Viết biên bản quyết định cho N1/N2/N3: run nào so được với R0, giá trị nào chưa được coi là kết quả, cách giữ bản công bố và ai cần xác nhận. Thiết kế ba ca nghiệm thu với input, expected và bằng chứng, trong đó có một ca quyền âm tính. Không tự thay ngày reference hoặc nới quyền để buộc số về 165.

## 10. Câu hỏi tự kiểm tra

1. Company Code nằm trong value help có chứng minh tài khoản được đọc actual của công ty đó không? Vì sao?
2. Vì sao fiscal period 011 không đủ để tái lập một báo cáo khi chưa biết fiscal year và variant?
3. Default, mandatory và hidden derivation khác nhau ở điểm nào khi kiểm một run thất bại?
4. Vì sao tổng 165 sau khi bỏ cặp +50/−50 vẫn chưa đạt hợp đồng phát sinh có truy vết?
5. Query đã Published có chứng minh mọi dòng trả về đã Posted và đúng quyền không?

## 11. Đáp án gợi ý

<details>
<summary>Đối chiếu bài thực hành sau khi đã tự giải</summary>

**Bài 1.** Một phiếu phù hợp có thể dùng các dòng dưới đây. Tên field kỹ thuật chưa có bằng chứng phải để chưa xác minh, không điền tên đoán.

| Nhóm | Đặc tả bàn giao | Chưa biết hoặc người xác nhận |
|---|---|---|
| Công ty | Bắt buộc; nhiều mã đơn include 0010/0020; default 0010; không interval | Chủ tổ chức xác nhận miền mã; security xác nhận quyền hữu hiệu |
| Thời gian | Năm 2026 và kỳ 011 bắt buộc; variant V1 đã xác minh; không tự đổi sang ngày chứng từ | Chủ lịch tài chính xác nhận tổ hợp; chủ query ánh xạ field |
| Trạng thái | Actual chỉ posted; giữ reversal signed; parked là worklist riêng | Field/codelist actual chưa cung cấp; chủ nguồn và kế toán xác nhận |
| Ngữ nghĩa cố định | Source/client đúng, ledger 0L, REV, currency và dấu được ghi rõ | Field amount/currency, query/provider/release và cutoff còn phải điền bằng bằng chứng |

Bốn ca tối thiểu dưới đây tách đầu vào người dùng khỏi giá trị hữu hiệu. Bỏ qua một ô đang có default không đồng nghĩa với biến rỗng; với filter mandatory còn phải kiểm yêu cầu xác nhận/nhập của framework đang dùng.

| Ca | Đầu vào hoặc điều kiện thử | Expected theo hợp đồng | Bằng chứng cần giữ |
|---|---|---|---|
| IN-01 thiếu công ty | Xóa lựa chọn, kiểm request/giá trị hữu hiệu vẫn không có Company Code; không còn default 0010 hợp lệ | Không công bố một run hợp lệ hay tự hiểu là mọi công ty. Nếu consumer điền lại 0010 thì đây là run có default, không phải ca rỗng; ghi nhận và thiết kế lại ca thử | Giá trị trước/sau áp default, request, thông báo và trạng thái run |
| IN-02 sai toán tử | Gửi khoảng 0010..0020 thay vì hai mã đơn include | Không thực thi khoảng trái hợp đồng; không âm thầm mở rộng sang mã nằm giữa. Chặn ở lớp hỗ trợ phù hợp và kiểm cả request thực tế | Cấu hình loại lựa chọn, toán tử gửi đi và phản hồi |
| IN-03 thiếu năm | Chọn kỳ 011, nhưng effective Fiscal Year rỗng và không có derivation hợp lệ | Chặn công bố kết quả, không chạy kỳ 011 của mọi năm. Nếu năm 2026 thực sự đã được điền thì không được ghi ca này là “thiếu năm” | Effective year/period/variant, log validation và run ID |
| IN-04 ngoài quyền | Chọn 0010/0020 với danh tính chỉ có quyền 0010 trong dữ kiện kiểm thử | Không trả dòng, tổng hay export của 0020. Consumer có thể lọc phần ngoài quyền hoặc từ chối cả request theo hành vi đã xác nhận; nếu từ chối thì không đòi phải có kết quả 0010 | Role hữu hiệu, danh tính thử, phản hồi và kiểm các đường output được duyệt |

Có thể bổ sung tổ hợp variant sai hoặc mã không tồn tại. Các dòng trên là expected thiết kế, cần chạy thật mới được ghi PASS; không coi bảng này là bằng chứng đã thử trên tenant.

**Bài 2.** Nguồn 1000 có ba khóa và 70; 2000 có hai khóa và 50; U-AB có năm khóa và 120. U-A có A1/A2/A3 và 70 nếu được cấp đường chi tiết. Raw signed phải so bằng hợp đồng dấu tương ứng, không tự lấy trị tuyệt đối.

| Đích độc lập | Quan sát/tính lại | Kết luận và bằng chứng |
|---|---|---|
| T1 | Chỉ A1/B1/B2, ba khóa; subtotal 70/50, total 120 | FAIL tập khóa: anti-join thiếu A2/A3 dù net 0. Cần log filter và danh sách nguồn/đích |
| T2 | Hiển thị 1000=130, 2000=−10, total 120; đủ năm khóa | FAIL phân bổ. So company của B1 trong source fact với dimension/mapping hiển thị; không sửa số tiền |
| T3 | U-A nhận 120, trong khi expected 70 | FAIL phạm vi quyền. Kiểm cùng run/input/data state và mọi đường output; security kiểm role hữu hiệu, không dùng admin làm bằng chứng thay |

Cần phân biệt một tập dữ liệu đúng cho U-AB với tập được phép của U-A; không sao chép file toàn bộ cho người dùng hạn chế để họ tự đối chiếu.

**Bài 3.** Theo posting kỳ 011: A gồm X1/X4, 90; B gồm X3, 50; total 140, ba khóa. Theo Document Date tháng 11: A gồm X1/X2, 60; B gồm X3, 50; total 110, ba khóa. Count đều 3 không chứng minh cùng tập.

| Đầu ra | A | B | Tổng | Tập hoặc trạng thái |
|---|---:|---:|---:|---|
| Posted theo kỳ 011 | 90 | 50 | 140 | X1/X3/X4 |
| Posted theo Document Date tháng 11 | 60 | 50 | 110 | X1/X2/X3 |
| Parked worklist | 25 | Không có trong đề | Không gộp actual | P1 chưa ghi sổ theo phân loại đề |
| Trạng thái chưa mapping | 7 | Không có trong đề | Không công bố là actual | U1 chờ chủ nguồn xác nhận |

Không có reversal flag không chứng minh đã posted: parked hoặc trạng thái chưa biết có thể không có cờ đó. Ngay cả các posted line không đảo vẫn có thể nằm khác kỳ do trường ngày khác nhau. Phải giữ ba điều kiện độc lập: actual eligibility, trục thời gian và quy tắc xử lý reversal.

**Bài 4.** Biên bản phải tách data state khỏi selection state. R0 là bản lịch sử có cutoff; N3 không sai chỉ vì không còn 165.

| Run | Trạng thái có thể kết luận | Quyết định |
|---|---|---|
| N1 | Query thành công nhưng effective 2026/012, total 25 | Không so 25 với actual 011 của R0. Ghi run riêng; chủ query xác nhận logic relative reference, chủ báo cáo quyết định có cần chế độ kỳ cố định |
| N2 | Derivation lỗi; 25 là số còn lại từ run khác | Không có kết quả mới hợp lệ. Đánh dấu lỗi, giữ log; không công bố 25 hoặc 0 là số kỳ 011 |
| N3 | Effective 011, nguồn mới có posting −7; A83/B75/tổng 158 | Đối chiếu cùng dữ liệu mới; nếu quy trình cho phép restatement, tạo bản R1 có người duyệt, giữ nguyên R0 và bằng chứng −7 |

| Ca nghiệm thu | Input | Expected | Bằng chứng/người xác nhận |
|---|---|---|---|
| NV-01 tái lập selection | Reference 30/11, effective 2026/011, dữ liệu R0, U-AB | Bảy khóa, 90/75/165; không phải 012/25 | Actual variable values, cutoff và nguồn; chủ query cùng chủ chỉ tiêu |
| NV-02 derivation rỗng | Run mới thiếu kết quả suy dẫn của biến ẩn bắt buộc | Run lỗi/chưa có kết quả hợp lệ; không dùng ô cũ | Error/run ID, request và trạng thái UI; chủ query xác nhận xử lý |
| NV-03 quyền âm tính | Dữ liệu N3, cùng 011, U-0 không có scope | Không lộ 83/75/158, dòng hay export thuộc tập bảo vệ | Kết quả runtime của U-0 và policy; security xác nhận, không giả định mọi consumer cùng thông báo |

Nếu không còn cách đọc trạng thái nguồn R0, NV-01 chưa đủ bằng chứng để khẳng định tái tạo snapshot. Có thể xác minh lại selection và đối chiếu với hồ sơ R0 đã lưu, nhưng không gọi current source là dữ liệu cũ. Không nới role để biến U-A thành U-AB chỉ nhằm tái tạo 165.

</details>

<details>
<summary>Đáp án các câu hỏi tự kiểm tra</summary>

1. Không. Value Help và Read là các phạm vi kiểm soát có thể khác nhau. Cần kiểm dữ liệu thực tế trả về cho đúng người dùng, bao gồm tổng và các đường lấy dữ liệu khác trong phạm vi bài kiểm.
2. Kỳ 011 có thể xuất hiện ở nhiều năm và mang nghĩa khác nhau theo lịch tài chính. Cần tổ hợp năm/kỳ/variant hoặc một trục ngày có mapping được duyệt; đồng thời phải giữ mốc nguồn nếu yêu cầu tái tạo kết quả cũ.
3. Default là giá trị gợi ý/khởi tạo theo cơ chế thực tế; mandatory yêu cầu đầu vào hợp lệ; derivation có thể cung cấp giá trị mà người dùng không thấy. Nếu suy dẫn biến ẩn bắt buộc lỗi, không được lấy số cũ còn trên màn hình làm kết quả của run mới.
4. Hai dòng bằng 0 ròng vẫn là hai sự kiện ghi sổ và hai khóa thuộc phạm vi đã chốt. Nếu hợp đồng cần giải thích và truy vết, bỏ chúng làm đứt bằng chứng dù total không đổi.
5. Không. Published mô tả vòng đời query, Posted mô tả ghi nhận nghiệp vụ. Quyền đọc và điều kiện dữ liệu phải được kiểm độc lập trên đúng nguồn/consumer, không suy từ trạng thái triển khai query.

</details>

## 12. Checklist nghiệm thu bộ biến

- [ ] Đã ghi query/provider, edition/release, consumer và trạng thái triển khai thực tế.
- [ ] Mỗi biến công ty có field, mã, toán tử, nhiều lựa chọn và quy tắc bỏ trống rõ ràng.
- [ ] Không chuyển danh sách mã thành khoảng hoặc bỏ số 0 đầu; đã thử mã ngoài danh mục.
- [ ] Trục thời gian có field hoặc đủ năm/kỳ/variant; quy tắc biên và kỳ đặc biệt đã được chủ báo cáo xác nhận.
- [ ] Default, mandatory, hidden và derivation được tách riêng; lưu giá trị hữu hiệu của đúng run.
- [ ] Trạng thái posted/parked/Billing/đảo/bù trừ có mapping nguồn, không dùng một nhãn chung mơ hồ.
- [ ] Ledger, tài khoản, currency, dấu và grain phù hợp chỉ tiêu; không cộng worklist vào actual.
- [ ] Đã so tập khóa, số dòng, subtotal theo công ty và total với nguồn cùng selection/cutoff.
- [ ] Có ca net-zero reversal, khác năm, ngày ở biên và period ngoài phạm vi.
- [ ] Expected theo từng danh tính đã được xác nhận; query/filter không bị dùng làm giải pháp thay cho phân quyền.
- [ ] Run lỗi, kết quả rỗng và số 0 nghiệp vụ được phân biệt; không công bố số của run trước.
- [ ] Bản điều chỉnh sau cutoff có run/version/người duyệt riêng; giữ bằng chứng bản đã công bố và không tự ghi đè.

## 13. Ghi nhớ

Ba ô công ty, kỳ và trạng thái chỉ có giá trị khi gắn với đúng nguồn, query và người chạy. Hãy chốt **mã và toán tử, ngữ nghĩa thời gian, chính sách chứng từ, giá trị hữu hiệu, tập khóa và bằng chứng run**. Một con số đúng không bù được phạm vi sai; một biến đã điền cũng không chứng minh rằng query đã chạy thành công hay tài khoản được phép xem mọi dữ liệu đã chọn.

## Tài liệu tham khảo

Các trang dưới đây là nguồn SAP chính thức đã được kiểm tra theo tiêu đề và định danh trang. Chọn lại product/release phù hợp trước khi áp dụng. Case, nhãn trạng thái chuẩn hóa và YAML trong bài là đặc tả học tập, không phải kết quả đã đo ở tenant thật hay cấu hình import dùng chung.

1. [SAP ABAP Platform 2021 — Defining Filters](https://help.sap.com/docs/ABAP_PLATFORM_2021/b5670aaaa2364a29935f40b16499972d/ea8f576796204d66b154b71dfa5fcafa.html): tra kiểu lựa chọn, nhiều giá trị, default, user input và derivation trong phạm vi công cụ được mô tả; không suy UI giống mọi release.
2. [SAP ABAP Platform — Consumption Annotations, nhánh 2023](https://help.sap.com/docs/ABAP_PLATFORM_NEW/fc4c71aa50014fd1b43721701471913d/0addf879b42e4aa2824f630803ccbdfa.html?version=202310.latest): tra mandatory, default, hidden và derivation ở framework analytical query; kiểm lỗi suy dẫn và giá trị lúc chạy.
3. [SAP S/4HANA Cloud — Fiscal Year Period by Fiscal Period](https://help.sap.com/docs/SAP_S4HANA_CLOUD/c0c54048d35849128be8e872df5bea6d/16b24573885447f5a3ad5cae18a92a62.html): tra `F_FsclYearPeriodByFsclPeriod`, ba đầu vào năm/kỳ/variant và phạm vi dùng của derivation function.
4. [SAP S/4HANA On-Premise — Journal Entry Item Browser](https://help.sap.com/docs/SAP_S4HANA_ON-PREMISE/ee6ff9b281d8448f96b4fe6c89f2bdc8/98a0b7ae68b14856acad8228201f77d7.html): ví dụ cụ thể về trường công ty, fiscal period, posting/document date, reversal và clearing; không coi danh sách field này có sẵn trong mọi provider.
5. [SAP S/4HANA On-Premise — Park Documents](https://help.sap.com/docs/SAP_S4HANA_ON-PREMISE/651d8af3ea974ad1a4d74449122c620e/3c6ed253913e4608e10000000a174cb4.html): phân biệt lưu parked với cập nhật transaction figures; dùng đúng phạm vi nghiệp vụ và phiên bản của tài liệu.
6. [SAP S/4HANA Cloud — How to Define Authorizations Based on Restrictions](https://help.sap.com/docs/SAP_S4HANA_CLOUD/53e36b5493804bcdb3f6f14de8b487dd/c926d691d7144f7dba16f8e12ad81d28.html): tra quyền qua business roles, tác động tổng hợp và khác biệt Read/Value Help; không dùng filter nhập liệu để thay authorization.
7. [SAP ABAP Analytics — Restricted Measures](https://help.sap.com/docs/ABAP_PLATFORM_NEW/68b9c2480c274cdcb8ef74297f302564/93ce971c9eaf49f1b41c72405cff48c8.html): phân biệt phạm vi query filter với hạn chế riêng của một measure, cần thiết khi đặt biến cho báo cáo nhiều kỳ.
8. [SAP ABAP Platform — Custom Analytical Queries and Services](https://help.sap.com/docs/ABAP_PLATFORM_2020/b5670aaaa2364a29935f40b16499972d/4ef099d254cd4f8a96df001496f53952.html): tra chức năng ứng dụng theo product/release đang chọn trên SAP Help, gồm field/filter và đường tiêu thụ; kiểm ứng dụng thực tế thay vì suy release chỉ từ nhãn trong URL hoặc giả định nút thao tác của đời cũ.
9. [SAP APIs for General Ledger Accounting — Operational Journal Entry Item](https://help.sap.com/docs/SAP_S4HANA_CLOUD/b978f98fc5884ff2aeb10c8fdeb8a43b/efabeff3bf8b4066ac03f0965d0a9327.html): ví dụ API cụ thể về khóa và field optional liên quan posted item, clearing, reversal, ngày và loại chứng từ; cần kiểm field thật có dữ liệu trong nguồn đã chọn.
